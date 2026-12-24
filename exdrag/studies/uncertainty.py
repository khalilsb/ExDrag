"""Propagate declared metrology, measured, batch, operating-point and model uncertainty through an inventory plan by
seeded sampling.

Every source states a bounded distribution, or names as-built readings or an instrument, and where it comes from.
With a measurement file the nominal is the article as built. A measured source resamples one record's readings with
replacement and reduces them as the record states, so its spread is how well those readings fix the as-built value.
A representativeness source moves a record's value by a stated offset or factor: how far the readings may sit from
the surface they stand for, which their scatter cannot show. A gauge source draws an instrument's actual bias uniformly over its stated limit, once for all its readings. Nothing is assumed: plan tolerance limits
carry no probability and are not sampled here. Each kind of source, and each source, is sampled alone and then all
are sampled together, on the same draws, so the spread from each and their interaction can be told apart.
"""
from hashlib import sha256
from html import escape
from math import fsum, isclose, sqrt
from random import Random
from statistics import quantiles, variance
from typing import Annotated, ClassVar, Literal

from pydantic import Field, model_validator

from ..accounting import evaluate, normalize
from ..artifacts import check_manifest, write_csv, write_manifest
from ..conditions import OperatingPoint
from ..io import load_data
from ..provenance import serialize
from ..records import Key, Positive, Record
from .as_built import _as_built, _check as _check_measurements, load_measurements, load_snapshot, reduce
from ..svg import SERIES, bar_chart, histogram
from .plan import Name, dimension_field, load_inventory

KINDS = ("metrology", "measured", "representativeness", "gauge", "batch", "operating_point", "model")
DIMENSIONS = Literal["signed_height_mm", "height_mm", "length_mm", "ks_um"]
TABLES = ("summary", "samples")
FILES = ("inventory.snapshot.json", "uncertainty.snapshot.json", "uncertainty.json", "index.html",
         *(f"{table}.csv" for table in TABLES))
MEASUREMENTS = "measurements.snapshot.json"
RESERVED = {"phase", "level", "set", "sample", "in_scope", "force_N", "counts", "all", "interaction", *KINDS}
# Below this many in-scope samples a 5% tail holds fewer than ten draws, so no tail percentile is reported.
TAIL_SAMPLES = 200


class Bounded(Record):
    """Bounded only, so no draw needs truncation and no geometry can leave its declared range by chance."""
    shape: Literal["uniform", "triangular"]
    low: float
    high: float
    mode: float | None = None

    @model_validator(mode="after")
    def bounded(self):
        if self.low > self.high:
            raise ValueError("Require low <= high")
        if (self.mode is None) != (self.shape == "uniform"):
            raise ValueError("A triangular distribution needs a mode; a uniform one takes none")
        if self.mode is not None and not self.low <= self.mode <= self.high:
            raise ValueError("Require low <= mode <= high")
        return self

    def draws(self, rng, n):
        if self.shape == "uniform":
            return [rng.uniform(self.low, self.high) for _ in range(n)]
        return [rng.triangular(self.low, self.high, self.mode) for _ in range(n)]


class Empirical(Record):
    """Values observed or derived elsewhere, such as air-data errors or test-to-prediction ratios, each equally
    likely. A draw picks one value by its own rng.random(), so it never leaves the observed range. Operating-point
    and model sources only: listed dimensions would be readings, which belong in a measurement file."""
    shape: Literal["empirical"]
    values: list[float] = Field(min_length=2)

    @property
    def low(self):
        return min(self.values)

    @property
    def high(self):
        return max(self.values)

    mode: ClassVar[None] = None

    def draws(self, rng, n):
        return [self.values[int(rng.random() * len(self.values))] for _ in range(n)]


Distribution = Annotated[Bounded | Empirical, Field(discriminator="shape")]


class Metrology(Record):
    """Uncertainty of a stated dimension, in plan units. One draw applies to every listed effect."""
    kind: Literal["metrology"]
    effects: list[Key] = Field(min_length=1)
    dimension: DIMENSIONS
    distribution: Bounded
    source: str

    @model_validator(mode="after")
    def physical(self):
        d = self.distribution
        if self.dimension == "signed_height_mm" and not d.low * d.high > 0:
            raise ValueError("A signed height may not reach or cross zero")
        if self.dimension in ("height_mm", "length_mm") and d.low <= 0:
            raise ValueError(f"{self.dimension} must stay positive")
        if self.dimension == "ks_um" and d.low < 0:
            raise ValueError("Roughness may not be negative")
        return self

    def target(self):
        return dimension_field(self.dimension)


class Batch(Record):
    """One production batch, such as a tool setting or a paint lot: one draw moves every listed effect from its own
    plan value, together. An offset is in plan units; a factor multiplies. The plan value must be a possible outcome."""
    kind: Literal["batch"]
    effects: list[Key] = Field(min_length=1)
    dimension: DIMENSIONS
    apply: Literal["offset", "factor"]
    distribution: Bounded
    source: str

    @model_validator(mode="after")
    def contains_plan_value(self):
        d, identity = self.distribution, 0.0 if self.apply == "offset" else 1.0
        if not d.low <= identity <= d.high:
            raise ValueError(f"A batch {self.apply} range must contain {identity:g}, so the plan value can occur")
        return self

    def target(self):
        return dimension_field(self.dimension)

    def value(self, plan_value, draw):
        """The geometry value, in SI, of an effect whose plan value is plan_value, for one draw."""
        return plan_value + draw / self.target()[1] if self.apply == "offset" else plan_value * draw


class MeasuredSource(Record):
    """One as-built record's readings, resampled with replacement and reduced by the record's own statistic."""
    kind: Literal["measured"]
    record: Name
    source: str


class Representativeness(Record):
    """How far one as-built record's value may sit from the surface its readings stand for, when they were taken
    where access allowed rather than at random. One draw moves the record's value after any resample and gauge
    redraw: an offset in the record's plan unit (µm of k_s for texture), or a factor. The range must contain 0 or 1,
    so the as-built value is a possible outcome."""
    kind: Literal["representativeness"]
    record: Name
    apply: Literal["offset", "factor"]
    distribution: Bounded
    source: str

    @model_validator(mode="after")
    def contains_as_built_value(self):
        d, identity = self.distribution, 0.0 if self.apply == "offset" else 1.0
        if not d.low <= identity <= d.high:
            raise ValueError(f"A representativeness {self.apply} range must contain {identity:g}, so the as-built "
                             "value can occur")
        return self

    def value(self, value, draw):
        """A record's value in plan units, moved by one draw."""
        return value + draw if self.apply == "offset" else value * draw


class GaugeSource(Record):
    """The bias an instrument keeps after calibration: one uniform draw over its stated limit, shared by every
    reading of every record taken with it, so it does not shrink as readings are added."""
    kind: Literal["gauge"]
    instrument: Name
    source: str


class OperatingPointSource(Record):
    """An offset, in the field's own units, added to every sampled phase. Only these fields reach a method."""
    kind: Literal["operating_point"]
    field: Literal["altitude_ft", "ktas", "isa_offset_K"]
    distribution: Distribution
    source: str


class Model(Record):
    """A factor on every row priced by one method. Exact for methods of the form q A C."""
    kind: Literal["model"]
    method: Key
    distribution: Distribution
    source: str

    @model_validator(mode="after")
    def nonnegative(self):
        if self.distribution.low < 0:
            raise ValueError("A model factor may not be negative")
        return self


Source = Annotated[Metrology | MeasuredSource | Representativeness | GaugeSource | Batch | OperatingPointSource | Model,
                   Field(discriminator="kind")]


class UncertaintyStudy(Record):
    version: Literal["1"]
    id: Name
    seed: Annotated[int, Field(ge=0)]
    samples: Annotated[int, Field(ge=10)]
    phases: list[Name] = Field(min_length=1)
    sources: dict[Name, Source] = Field(min_length=1)
    max_standard_error_counts: Positive | None = None
    measurements: Name | None = None
    applicability: str

    @model_validator(mode="after")
    def one_source_per_target(self):
        if RESERVED & self.sources.keys():
            raise ValueError(f"Source names may not be {', '.join(sorted(RESERVED))}")
        seen = set()
        for name, s in self.sources.items():
            if s.kind in ("metrology", "batch"):
                # A measured dimension and a production batch on the same dimension are never stacked.
                keys = [("dimension", effect, s.dimension) for effect in s.effects]
            elif s.kind == "measured":
                keys = [("record", s.record)]
            elif s.kind == "representativeness":
                keys = [("representativeness", s.record)]
            elif s.kind == "gauge":
                keys = [("instrument", s.instrument)]
            elif s.kind == "operating_point":
                keys = [("operating_point", s.field)]
            else:
                keys = [("model", s.method)]
            if seen & set(keys) or len(set(keys)) != len(keys):
                raise ValueError(f"{name} repeats a target of another source")
            seen.update(keys)
        if len(set(self.phases)) != len(self.phases):
            raise ValueError("Duplicate phase")
        if self.measurements is None and any(s.kind in ("measured", "representativeness", "gauge")
                                             for s in self.sources.values()):
            raise ValueError("A measured, representativeness or gauge source needs the id of its measurement file "
                             "in measurements")
        return self

    def kinds(self):
        return [k for k in KINDS if any(s.kind == k for s in self.sources.values())]

    def draws(self, measurements=None):
        """One stream per source, seeded from the study seed and the source name, never from hash().

        A measured draw picks as many readings as the record holds, each index from one rng.random(), and reduces
        them; the index rule is written out so the draws do not depend on how the library implements choice.
        """
        result = {}
        for name, s in self.sources.items():
            digest = sha256(f"{self.seed}:{name}".encode()).digest()
            rng = Random(int.from_bytes(digest[:8], "big"))
            if s.kind == "measured":
                record = measurements.records[s.record]
                values, n, areas = record.values(), len(record.readings), record.areas
                draws = []
                for _ in range(self.samples):
                    picks = [int(rng.random() * n) for _ in range(n)]
                    # An area travels with its reading, so a resample is weighted as the record is.
                    draws.append(reduce([values[i] for i in picks], record.reduction,
                                        None if areas is None else [areas[i] for i in picks]))
                result[name] = draws
            elif s.kind == "gauge":
                low, high = measurements.instruments[s.instrument].bias.range()
                result[name] = [rng.uniform(low, high) for _ in range(self.samples)]
            else:
                result[name] = s.distribution.draws(rng, self.samples)
        return result


def load_uncertainty(path):
    return UncertaintyStudy.model_validate(load_data(path))


def _scope(result):
    return (tuple((r["effect"], r["status"]) for r in result["rows"]), tuple(result["missing_effects"]))


def _total(result, factors):
    """Evaluated subtotal with each method's rows scaled by its factor, as accounting.evaluate sums them."""
    active = [r for r in result["rows"] if r["action"] == "add" and r["force_N"] is not None]
    if not active:
        return None
    force = fsum(r["force_N"] * factors.get(r["method"], 1.0) for r in active)
    return normalize(force, result["q_inf_Pa"], result["S_ref_m2"])


def _nominal(plan, phase, measurements):
    """The drawing, or with a measurement file the article as built."""
    return plan.build(phase, "nominal") if measurements is None else _as_built(plan, phase, measurements)


def _case(plan, phase, study, values, measurements=None):
    """The nominal case of one phase with the drawn dimension and operating-point values applied."""
    point = plan.points[phase]
    offsets = {s.field: values[n] for n, s in study.sources.items() if s.kind == "operating_point" and n in values}
    if offsets:
        data = point.model_dump()
        data.update({field: data[field] + offset for field, offset in offsets.items()})
        point = OperatingPoint.model_validate(data)
    case = _nominal(plan.model_copy(update={"points": {**plan.points, phase: point}}), phase, measurements)
    primary = {f.effect: f for f in case.features if f.action != "comparison"}
    if measurements is not None:
        resampled = {s.record: values[n] for n, s in study.sources.items() if s.kind == "measured" and n in values}
        actual = {s.instrument: values[n] for n, s in study.sources.items() if s.kind == "gauge" and n in values}
        moved = {s.record: (s, values[n]) for n, s in study.sources.items()
                 if s.kind == "representativeness" and n in values}
        for name, record in measurements.records.items():
            if not record.priced or name not in resampled and record.instrument not in actual and name not in moved:
                continue
            value = resampled[name] if name in resampled else record.reduced()
            if record.instrument in actual:
                value = measurements.instruments[record.instrument].bias.redraw(value, actual[record.instrument])
            if name in moved:
                # After the bias: the surface differs from what a corrected reading shows.
                source, draw = moved[name]
                value = source.value(value, draw)
            field, scale = record.target()
            setattr(primary[record.effect].geometry, field, value / scale)
    for name, s in study.sources.items():
        if s.kind not in ("metrology", "batch") or name not in values:
            continue
        field, scale = s.target()
        for effect in s.effects:
            geometry = primary[effect].geometry
            value = values[name] / scale if s.kind == "metrology" else s.value(getattr(geometry, field), values[name])
            setattr(geometry, field, value)
    return case


def _physical(dimension, plan_value, value):
    """The rules Metrology.physical applies to a stated range, applied to one drawn geometry value."""
    if dimension == "signed_height_mm":
        return value * plan_value > 0
    return value > 0 if dimension in ("height_mm", "length_mm") else value >= 0


def _check_measurements_link(plan, study, measurements, nominal):
    """The statements and the measurement file must name each other, and the file owns the dimensions it covers."""
    if (study.measurements, measurements is not None) == (None, True):
        raise ValueError(f"Measurements {measurements.id} were given, but the statements name none")
    if study.measurements is None:
        return
    if measurements is None:
        raise ValueError(f"The statements sample measurements {study.measurements}; supply that file")
    if measurements.id != study.measurements:
        raise ValueError(f"The statements sample measurements {study.measurements}, not {measurements.id}")
    _check_measurements(plan, measurements)
    covered = {(r.effect, r.limit_dimension()) for r in measurements.records.values()}
    def priced(name, record):
        for phase, result in nominal.items():
            if not any(r["effect"] == record.effect and r["force_N"] is not None for r in result["rows"]):
                raise ValueError(f"{name}: {record.effect} is not priced as built at {phase}")

    for name, s in study.sources.items():
        if s.kind in ("measured", "representativeness"):
            record = measurements.records.get(s.record)
            if record is None:
                raise ValueError(f"{name}: no record {s.record} in measurements {measurements.id}")
            if not record.priced:
                raise ValueError(f"{name}: {s.record}: {record.effect} {record.dimension} is checked against its "
                                 "limits, not priced")
            priced(name, record)
            if s.kind == "representativeness":
                _check_reach(name, s, record, study, measurements)
        elif s.kind == "gauge":
            instrument = measurements.instruments.get(s.instrument)
            if instrument is None:
                raise ValueError(f"{name}: no instrument {s.instrument} in measurements {measurements.id}")
            if instrument.bias is None:
                raise ValueError(f"{name}: instrument {s.instrument} states no calibrated bias")
            served = [r for r in measurements.records.values() if r.instrument == s.instrument]
            if not served:
                raise ValueError(f"{name}: instrument {s.instrument} took no reading in {measurements.id}")
            served = [r for r in served if r.priced]
            if not served:
                raise ValueError(f"{name}: instrument {s.instrument} serves only records checked against limits, "
                                 "which are not priced")
            for record in served:
                priced(name, record)
        elif s.kind in ("metrology", "batch"):
            for effect in s.effects:
                if (effect, s.dimension) in covered:
                    raise ValueError(f"{name}: {effect} {s.dimension} is measured in {measurements.id}; "
                                     "sample it as a measured source")


def _check_reach(name, s, record, study, measurements):
    """A representativeness draw may not make the record's value unphysical from any value the other sources on the
    record can give it: a reduced resample lies between the smallest and largest reading, each corrected at either
    end of the remaining bias if the instrument is sampled."""
    resampled = any(o.kind == "measured" and o.record == s.record for o in study.sources.values())
    bias = measurements.instruments[record.instrument].bias
    # A gauge source on an instrument without a bias is refused by its own check.
    sampled = bias is not None and any(o.kind == "gauge" and o.instrument == record.instrument
                                       for o in study.sources.values())
    actuals = bias.range() if sampled else (None,)
    reach = [v for actual in actuals for v in (record.values(actual) if resampled else [record.reduced(actual)])]
    dimension, as_built = record.limit_dimension(), record.reduced()
    for value in (min(reach), max(reach)):
        for end in (s.distribution.low, s.distribution.high):
            if not _physical(dimension, as_built, s.value(value, end)):
                raise ValueError(f"{name}: {record.effect} {dimension} {value:g} would reach {s.value(value, end):g} "
                                 "at the end of the representativeness range")


def _check_targets(plan, study, nominal):
    """Every source must act on something the plan prices, from inside its own stated range."""
    case = plan.build(study.phases[0], "nominal")
    primary = {f.effect: f for f in case.features if f.action != "comparison"}
    for name, s in study.sources.items():
        if s.kind in ("metrology", "batch"):
            field, scale = s.target()
            for effect in s.effects:
                row = primary.get(effect)
                if row is None or row.action != "add":
                    raise ValueError(f"{name}: {effect} is not a primary addition in the plan")
                value = getattr(row.geometry, field, None)
                if value is None:
                    raise ValueError(f"{name}: {effect} has no {field}")
                for phase, result in nominal.items():
                    if not any(r["effect"] == effect and r["force_N"] is not None for r in result["rows"]):
                        raise ValueError(f"{name}: {effect} is not priced at nominal {phase}")
                d = s.distribution
                if s.kind == "batch":
                    for extreme in (s.value(value, d.low), s.value(value, d.high)):
                        if not _physical(s.dimension, value, extreme):
                            raise ValueError(f"{name}: {effect} {s.dimension} {value * scale:g} would reach "
                                             f"{extreme * scale:g} at the end of the batch range")
                elif not (d.low <= value * scale <= d.high or isclose(value * scale, d.low)
                          or isclose(value * scale, d.high)):
                    raise ValueError(f"{name}: the plan's {effect} {s.dimension} {value * scale:g} "
                                     f"lies outside the stated range")
        elif s.kind == "model":
            if not any(r["method"] == s.method and r["force_N"] is not None
                       for result in nominal.values() for r in result["rows"]):
                raise ValueError(f"{name}: method {s.method} prices no row in the sampled phases")


def _stats(phase, level, kind, nominal, totals, out_of_scope):
    counts = [t["counts"] for t in totals]
    forces = [t["force_N"] for t in totals]
    n = len(counts)
    row = dict(phase=phase, level=level, set=kind, samples=n + out_of_scope, in_scope=n, out_of_scope=out_of_scope,
               nominal_counts=nominal["counts"], nominal_force_N=nominal["force_N"])
    if n < 2:
        return dict(row, mean_counts=None, mean_shift_counts=None, sd_counts=None, variance_counts2=None,
                    se_mean_counts=None, split_half_counts=None, p05_counts=None, p50_counts=None,
                    p95_counts=None, mean_force_N=None, sd_force_N=None)
    mean = fsum(counts) / n
    half = n // 2
    cuts = quantiles(counts, n=20, method="inclusive")
    tails = n >= TAIL_SAMPLES
    return dict(row, mean_counts=mean, mean_shift_counts=mean - nominal["counts"], sd_counts=sqrt(variance(counts)),
                variance_counts2=variance(counts), se_mean_counts=sqrt(variance(counts) / n),
                split_half_counts=fsum(counts[half:]) / (n - half) - fsum(counts[:half]) / half,
                p05_counts=cuts[0] if tails else None, p50_counts=cuts[9], p95_counts=cuts[18] if tails else None,
                mean_force_N=fsum(forces) / n, sd_force_N=sqrt(variance(forces)))


def _interaction(nominal, paired, parts):
    """What the parts (kinds, or single sources) do not add up to, sample by sample on shared draws.

    The additive prediction of sample i is the nominal plus each part's own change on the same draws. Comparing
    variances of the joint and additive samples, rather than subtracting the parts' variances, cancels the chance
    covariance between independent parts, which at finite n can be as large as the interaction itself.
    """
    if any(paired[k] is None for k in [*parts, "all"]):
        return dict(mean_shift_counts=None, variance_counts2=None)
    joint = paired["all"]
    additive = [nominal + fsum(paired[k][i] - nominal for k in parts) for i in range(len(joint))]
    return dict(mean_shift_counts=(fsum(joint) - fsum(additive)) / len(joint),
                variance_counts2=variance(joint) - variance(additive))


def _results(plan, study, measurements=None):
    for phase in study.phases:
        if phase not in plan.points:
            raise ValueError(f"Unknown phase {phase}")
    nominal = {phase: evaluate(_nominal(plan, phase, measurements)) for phase in study.phases}
    _check_measurements_link(plan, study, measurements, nominal)
    _check_targets(plan, study, nominal)
    draws = study.draws(measurements)
    names = list(study.sources)
    summary, samples = [], []
    kinds = study.kinds()
    sets = [("kind", k, [n for n in names if study.sources[n].kind == k]) for k in kinds]
    sets += [("source", n, [n]) for n in names] + [("all", "all", names)]
    for phase in study.phases:
        base = nominal[phase]
        reference = _total(base, {})
        scope = _scope(base)
        paired, evaluated = {}, {}
        for level, name, active in sets:
            # A set drawing the same sources as an earlier one, such as a kind with one source, reuses its samples.
            if frozenset(active) not in evaluated:
                case_changing = [n for n in active if study.sources[n].kind != "model"]
                rows = []
                for i in range(study.samples):
                    values = {n: draws[n][i] for n in active}
                    factors = {study.sources[n].method: values[n] for n in active
                               if study.sources[n].kind == "model"}
                    result = evaluate(_case(plan, phase, study, values, measurements)) if case_changing else base
                    in_scope = _scope(result) == scope
                    rows.append((values, _total(result, factors) if in_scope else None))
                evaluated[frozenset(active)] = rows
            rows = evaluated[frozenset(active)]
            totals = [t for _, t in rows if t is not None]
            out = len(rows) - len(totals)
            for i, (values, total) in enumerate(rows):
                samples.append(dict(phase=phase, level=level, set=name, sample=i, in_scope=total is not None,
                                    force_N=None if total is None else total["force_N"],
                                    counts=None if total is None else total["counts"],
                                    **{n: values.get(n) for n in names}))
            summary.append(_stats(phase, level, name, reference, totals, out))
            paired[name] = [t["counts"] for t in totals] if out == 0 else None
        for level, parts in (("kind", kinds), ("source", names)):
            summary.append(dict(phase=phase, level=level, set="interaction",
                                **_interaction(reference["counts"], paired, parts)))
    limit = study.max_standard_error_counts
    if limit is not None:
        for row in summary:
            if row["set"] == "all" and (row["se_mean_counts"] is None or row["se_mean_counts"] > limit):
                raise ValueError(f"Not converged: {row['phase']} standard error of the mean "
                                 f"{row['se_mean_counts']} counts exceeds the limit {limit:g}")
    columns = list(summary[0])
    summary = [{c: row.get(c) for c in columns} for row in summary]
    return dict(version="2", summary=summary, samples=samples)


def _number(value, digits=6, sign=False):
    return "—" if value is None else f"{value:+.{digits}f}" if sign else f"{value:.{digits}f}"


def _variance_shares(summary, phases):
    """Each source's variance alone, and the interaction, as a percentage of the variance of all together."""
    values = {}
    for phase in phases:
        rows = [r for r in summary if r["phase"] == phase]
        total = next((r["variance_counts2"] for r in rows if r["level"] == "all"), None)
        for r in rows:
            if r["level"] == "source":
                share = None if not total or r["variance_counts2"] is None else 100*r["variance_counts2"]/total
                values.setdefault(r["set"], {})[phase] = share
    shares = [(name, tuple(by_phase.get(p) for p in phases)) for name, by_phase in values.items()]
    if all(v is None for _, vs in shares for v in vs):
        return ""
    shares.sort(key=lambda row: (row[0] == "interaction", -max((v for v in row[1] if v is not None), default=0)))
    chart = bar_chart(shares, title="Share of the variance, by source", unit="Percent of all sources together",
                      ids=("vt", "vd"), fmt=lambda v: f"{v:.1f}%",
                      series=[(p.capitalize(), SERIES[k % len(SERIES)]) for k, p in enumerate(phases)],
                      description="Variance of the drag counts with each source sampled alone, and the "
                                  "interaction, as a percentage of the variance with every source together.")
    return ("<p>A share is the variance with that source alone over the variance with all together. The shares and "
            "the interaction need not add to 100%: the rest is chance covariance between sources at this sample "
            "count.</p>" + chart)


def render(result, plan, study, measurements=None):
    def table(head, rows):
        return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
                + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>"
                                                   for r in rows) + "</tbody></table></div>")

    def described(s):
        if s.kind == "measured":
            r = measurements.records[s.record]
            values = r.values()
            unit = r.limit_dimension()
            of = f"{len(values)} readings" if r.repeat_readings is None else (
                f"{len(values)} points from {sum(r.repeats())} readings")
            if r.areas is not None:
                of += f", effective {r.effective_readings():.3g}"
            return ["measured", escape(f"{r.effect} · {unit} · {r.reduction} of {of}"),
                    f"resampled readings {min(values):g} to {max(values):g}", escape(s.source)]
        if s.kind == "representativeness":
            r = measurements.records[s.record]
            d = s.distribution
            mode = "" if d.mode is None else f", mode {d.mode:g}"
            return ["representativeness", escape(f"{r.effect} · {r.limit_dimension()} {s.apply} · {s.record}"),
                    f"{d.shape} {d.low:g} to {d.high:g}{mode}", escape(s.source)]
        if s.kind == "gauge":
            bias = measurements.instruments[s.instrument].bias
            served = [n for n, r in measurements.records.items() if r.instrument == s.instrument and r.priced]
            low, high = bias.range()
            return ["gauge", escape(f"{s.instrument} {bias.form} bias · {', '.join(served)}"),
                    f"uniform {low:g} to {high:g}", escape(s.source)]
        d = s.distribution
        if d.shape == "empirical":
            mode = f", {len(d.values)} values"
        else:
            mode = "" if d.mode is None else f", mode {d.mode:g}"
        if s.kind == "metrology":
            target = f"{', '.join(s.effects)} · {s.dimension}"
        elif s.kind == "batch":
            target = f"{', '.join(s.effects)} · {s.dimension} {s.apply}"
        elif s.kind == "operating_point":
            target = f"{s.field} offset"
        else:
            target = f"{s.method} factor"
        return [escape(s.kind.replace("_", " ")), escape(target), f"{d.shape} {d.low:g} to {d.high:g}{mode}",
                escape(s.source)]

    charts = []
    for phase in study.phases:
        values = [s["counts"] for s in result["samples"]
                  if s["phase"] == phase and s["set"] == "all" and s["in_scope"]]
        row = next((r for r in result["summary"] if r["phase"] == phase and r["set"] == "all"), None)
        if len(values) < 2 or row is None:
            continue
        marks = [("nominal", row["nominal_counts"])] + [
            (name, row[key]) for name, key in (("P5", "p05_counts"), ("P95", "p95_counts")) if row[key] is not None]
        charts.append(histogram(values, title=f"{phase.capitalize()}: every source together", xlabel="Drag counts",
                                ids=(f"{phase}-t", f"{phase}-d"), marks=marks,
                                description="Distribution of the evaluated drag counts over the in-scope samples "
                                            "of the set all, with the nominal and the tail percentiles."))
    sources = [[escape(n), *described(s)] for n, s in study.sources.items()]
    rows = []
    for r in result["summary"]:
        if r["set"] == "interaction":
            rows.append([r["phase"], f'interaction by {r["level"]}', "", "", _number(r["mean_shift_counts"], sign=True),
                         "", "", _number(r["variance_counts2"], 9, True), "", ""])
            continue
        label = r["set"].replace("_", " ") if r["level"] != "source" else f'<code>{escape(r["set"])}</code>'
        rows.append([r["phase"], label, f'{r["in_scope"]} / {r["samples"]}',
                     _number(r["nominal_counts"]), _number(r["mean_shift_counts"], sign=True), _number(r["sd_counts"]),
                     _number(r["se_mean_counts"]), _number(r["variance_counts2"], 9), _number(r["p05_counts"]),
                     _number(r["p95_counts"])])
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ExDrag | Uncertainty</title><style>
body{font:16px/1.55 system-ui;color:#173547;background:#f8fafb;max-width:1100px;margin:4% auto;padding:0 3%}
h1,h2{line-height:1.2}a{color:#00685c}.scroll{overflow:auto}table{width:100%;border-collapse:collapse}
th,td{padding:9px 12px;border-bottom:1px solid #dce6ec;text-align:left;white-space:nowrap}
th{background:#173547;color:white}aside{padding:12px;background:#fff4df;border-left:4px solid #b67425}
svg{max-width:100%;height:auto;display:block;margin:12px 0}</style><h1>Uncertainty</h1>
""" + f"<p>{escape(plan.configuration)} · {escape(plan.geometry_revision)} · seed {study.seed} · " \
        f"{study.samples} samples per set</p>" + (
            "" if measurements is None else
            f"<p>Nominal: the article as built from measurements {escape(measurements.id)}, "
            f"{escape(measurements.article)}, {escape(measurements.date)}.</p>") + \
        f"<aside>{escape(study.applicability)}</aside>" + """
<p><a href="summary.csv">Summary</a> · <a href="samples.csv">Every sample</a> · <a href="uncertainty.json">Full results</a></p>
<h2>Sources</h2>""" + table(["Name", "Kind", "Target", "Distribution", "Source"], sources) + """
<h2>Drag counts by source kind and by source</h2>
<p>Each kind and each source is sampled alone, then all together, on the same draws. Counts are on each sample's own
freestream pressure; <a href="summary.csv">the summary</a> also gives force. Interaction compares all
together with the nominal plus each kind's, or each source's, own change on the same draw: the difference in mean and
in variance.
Tail percentiles need at least """ + str(TAIL_SAMPLES) + """
in-scope samples. A sample that changes coverage is out of scope and is never averaged.</p>""" + "".join(charts) \
        + _variance_shares(result["summary"], study.phases) + table(
        ["Phase", "Set", "In scope", "Nominal", "Mean shift", "SD", "SE of mean", "Variance", "P5", "P95"], rows) \
        + "</html>"


def _files(study):
    return [*FILES, MEASUREMENTS] if study.measurements is not None else list(FILES)


def run(out, inventory_path, study_path, measurements_path=None):
    plan, study = load_inventory(inventory_path), load_uncertainty(study_path)
    measurements = None if measurements_path is None else load_measurements(measurements_path)
    result = _results(plan, study, measurements)
    out.mkdir(parents=True, exist_ok=False)
    snapshots = [("inventory.snapshot.json", plan), ("uncertainty.snapshot.json", study)]
    for filename, model in snapshots + ([(MEASUREMENTS, measurements)] if measurements is not None else []):
        (out / filename).write_text(model.model_dump_json(indent=2) + "\n", encoding="utf-8")
    for table in TABLES:
        write_csv(out / f"{table}.csv", result[table])
    (out / "uncertainty.json").write_bytes(serialize(result))
    (out / "index.html").write_bytes(render(result, plan, study, measurements).encode())
    write_manifest(out / "uncertainty.manifest.json", out, _files(study))
    return result


def verify(out):
    """Check hashes, then resample from the saved seed and require the same results. Returns the sample count."""
    manifest = load_data(out / "uncertainty.manifest.json")
    names = [*FILES, MEASUREMENTS] if (out / MEASUREMENTS).exists() else list(FILES)
    check_manifest(out, manifest, names, "uncertainty")
    study = load_uncertainty(out / "uncertainty.snapshot.json")
    if names != _files(study):
        raise ValueError("The saved statements and measurement snapshot do not belong together")
    plan = load_inventory(out / "inventory.snapshot.json")
    measurements = None if study.measurements is None else load_snapshot(out / MEASUREMENTS)
    result = _results(plan, study, measurements)
    if load_data(out / "uncertainty.json") != result:
        raise ValueError("Uncertainty replay mismatch")
    return len(result["samples"])
