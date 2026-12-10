"""DEF10 (ADR 0139): my default of an indicator never changes a value it computes.

My default's params go through ``AppSettings`` (JSON in ``app.db``) and come back the same, in type
and value, so an indicator added with them computes what the same params compute without them; and
a value at a bar still uses only the bars up to it.
"""

from __future__ import annotations

import numpy as np
from hypothesis import assume, given, settings

from app.indicators.registry import IndicatorSpec, InvalidParamsError, ParamValue
from app.models.bars import BarFrame
from app.models.settings import AppSettings
from tests.golden.harness import check_no_lookahead
from tests.property.test_default_chart_properties import bars, indicators


def _saved(spec: IndicatorSpec, params: dict[str, ParamValue]) -> dict[str, ParamValue]:
    """The params after a round trip through my defaults, as JSON."""
    doc = AppSettings().model_dump(mode="json")
    doc["my_defaults"]["indicators"] = {spec.id: {"params": params}}
    read = AppSettings.model_validate_json(AppSettings.model_validate(doc).model_dump_json())
    return read.my_defaults.indicators[spec.id].params


@settings(max_examples=80, deadline=None)
@given(indicator=indicators(), frame=bars())
def test_my_default_computes_what_the_same_params_compute(
    indicator: tuple[IndicatorSpec, dict[str, ParamValue]], frame: BarFrame
) -> None:
    spec, params = indicator
    saved = _saved(spec, params)
    assert saved == params
    assert all(type(saved[k]) is type(v) for k, v in params.items())
    try:
        without = spec.run(frame, params)
    except InvalidParamsError:
        assume(False)
        return
    mine = spec.run(frame, saved)
    for name, values in without.items():
        np.testing.assert_allclose(mine[name], values, rtol=1e-9, atol=1e-12, equal_nan=True)
    check_no_lookahead(spec, frame, saved, range(0, len(frame), max(1, len(frame) // 6)))
