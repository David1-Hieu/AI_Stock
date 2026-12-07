"""Config-driven recommendation layer.

Separates:
1) structural quality from the Scoring Engine (Final Score), and
2) short-term tactical evidence from the Five-Day Analyzer.

The LLM may explain the structured result later, but it must not invent or
override the underlying system action.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "recommendation_config.json"


def _num(value: Any) -> Optional[float]:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _load_config(path: Optional[Path | str] = None) -> Dict[str, Any]:
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    with config_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("recommendation_config.json must contain a JSON object")
    return data


def _quality_band(final_score: Optional[float], cfg: Mapping[str, Any]) -> str:
    value = _num(final_score)
    if value is None:
        return "UNKNOWN"

    bands = cfg.get("quality_bands", {}) if isinstance(cfg, Mapping) else {}
    strong = _num(bands.get("STRONG")) or 80.0
    good = _num(bands.get("GOOD")) or 65.0
    neutral = _num(bands.get("NEUTRAL")) or 50.0

    if value >= strong:
        return "STRONG"
    if value >= good:
        return "GOOD"
    if value >= neutral:
        return "NEUTRAL"
    return "WEAK"


def _tactical_state(score: int, cfg: Mapping[str, Any]) -> str:
    states = cfg.get("tactical_states", {}) if isinstance(cfg, Mapping) else {}
    positive = int(_num(states.get("POSITIVE")) or 4)
    constructive = int(_num(states.get("CONSTRUCTIVE")) or 2)
    caution = int(_num(states.get("CAUTION")) or -2)
    negative = int(_num(states.get("NEGATIVE")) or -5)

    if score >= positive:
        return "POSITIVE"
    if score >= constructive:
        return "CONSTRUCTIVE"
    if score <= negative:
        return "NEGATIVE"
    if score <= caution:
        return "CAUTION"
    return "NEUTRAL"


def _matrix_action(quality_band: str, tactical_state: str, cfg: Mapping[str, Any]) -> str:
    matrix = cfg.get("action_matrix", {}) if isinstance(cfg, Mapping) else {}
    if quality_band == "UNKNOWN":
        return "WATCH"
    row = matrix.get(quality_band, {}) if isinstance(matrix, Mapping) else {}
    if isinstance(row, Mapping):
        action = row.get(tactical_state)
        if action:
            return str(action)
    return "WATCH"


def recommend(
    analysis: Dict[str, Any],
    *,
    config_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    if not analysis.get("success"):
        return {
            **analysis,
            "recommendation_version": None,
            "quality_band": "UNKNOWN",
            "tactical_state": "UNKNOWN",
            "system_action": "WAIT_FOR_DATA",
            "confidence": "LOW",
            "rule_score": 0,
            "tactical_score": 0,
            "signals": [],
            "risks": [],
        }

    cfg = _load_config(config_path)
    rules = cfg.get("tactical_rules", {}) or {}

    score = 0
    signals: List[str] = []
    risks: List[str] = []
    evidence: Dict[str, bool] = {}

    ret = _num(analysis.get("return_5d"))
    rs = _num(analysis.get("relative_strength_vnindex"))
    rs30 = _num(analysis.get("relative_strength_vn30"))
    tech_change = _num(analysis.get("technical_score_change"))
    rsi = _num(analysis.get("rsi_end"))
    macd = _num(analysis.get("macd_end"))
    macd_signal = _num(analysis.get("macd_signal_end"))
    drawdown = _num(analysis.get("max_drawdown_5d"))
    final_score = _num(analysis.get("final_score"))

    rule = rules.get("return_5d", {})
    evidence["return_5d"] = ret is not None
    if ret is not None:
        if ret >= float(rule.get("positive_threshold", 3.0)):
            score += int(rule.get("positive_points", 2))
            signals.append(f"Giá tăng {ret:.2f}% trong 5 phiên")
        elif ret <= float(rule.get("negative_threshold", -3.0)):
            score += int(rule.get("negative_points", -2))
            risks.append(f"Giá giảm {abs(ret):.2f}% trong 5 phiên")

    rule = rules.get("relative_strength_vnindex", {})
    evidence["relative_strength_vnindex"] = rs is not None
    if rs is not None:
        if rs >= float(rule.get("positive_threshold", 2.0)):
            score += int(rule.get("positive_points", 2))
            signals.append(f"Mạnh hơn VNIndex {rs:.2f} điểm %")
        elif rs <= float(rule.get("negative_threshold", -2.0)):
            score += int(rule.get("negative_points", -2))
            risks.append(f"Yếu hơn VNIndex {abs(rs):.2f} điểm %")

    rule = rules.get("relative_strength_vn30", {})
    evidence["relative_strength_vn30"] = rs30 is not None
    if rs30 is not None:
        if rs30 >= float(rule.get("positive_threshold", 2.0)):
            score += int(rule.get("positive_points", 1))
            signals.append(f"Mạnh hơn VN30 {rs30:.2f} điểm %")
        elif rs30 <= float(rule.get("negative_threshold", -2.0)):
            score += int(rule.get("negative_points", -1))
            risks.append(f"Yếu hơn VN30 {abs(rs30):.2f} điểm %")

    rule = rules.get("technical_score_change", {})
    evidence["technical_score_change"] = tech_change is not None
    if tech_change is not None:
        if tech_change >= float(rule.get("positive_threshold", 5.0)):
            score += int(rule.get("positive_points", 2))
            signals.append(f"Technical Score cải thiện +{tech_change:.1f}")
        elif tech_change <= float(rule.get("negative_threshold", -5.0)):
            score += int(rule.get("negative_points", -2))
            risks.append(f"Technical Score suy yếu {tech_change:.1f}")

    rule = rules.get("macd", {})
    evidence["macd"] = macd is not None and macd_signal is not None
    if macd is not None and macd_signal is not None:
        if macd > macd_signal:
            score += int(rule.get("bullish_points", 1))
            signals.append("MACD đang nằm trên Signal")
        else:
            score += int(rule.get("bearish_points", -1))
            risks.append("MACD đang nằm dưới Signal")

    rule = rules.get("rsi", {})
    evidence["rsi"] = rsi is not None
    if rsi is not None:
        balanced_min = float(rule.get("balanced_min", 45.0))
        balanced_max = float(rule.get("balanced_max", 65.0))
        overbought = float(rule.get("overbought", 70.0))
        weak = float(rule.get("weak", 35.0))
        if balanced_min <= rsi <= balanced_max:
            score += int(rule.get("balanced_points", 1))
            signals.append(f"RSI {rsi:.1f} ở vùng động lượng cân bằng")
        elif rsi >= overbought:
            score += int(rule.get("extreme_points", -1))
            risks.append(f"RSI {rsi:.1f} ở vùng cao, hạn chế mua đuổi")
        elif rsi < weak:
            score += int(rule.get("extreme_points", -1))
            risks.append(f"RSI {rsi:.1f} cho thấy động lượng yếu")

    rule = rules.get("drawdown_5d", {})
    evidence["max_drawdown_5d"] = drawdown is not None
    if drawdown is not None and drawdown <= float(rule.get("warning_threshold", -5.0)):
        score += int(rule.get("warning_points", -1))
        risks.append(f"Drawdown 5 phiên {drawdown:.2f}%")

    evidence["final_score"] = final_score is not None
    quality = _quality_band(final_score, cfg)
    tactical = _tactical_state(score, cfg)
    action = _matrix_action(quality, tactical, cfg)

    evidence_count = sum(1 for available in evidence.values() if available)
    confidence_cfg = cfg.get("confidence", {}) or {}
    high_min_evidence = int(_num(confidence_cfg.get("high_min_evidence")) or 6)
    high_min_abs_score = int(_num(confidence_cfg.get("high_min_abs_tactical_score")) or 3)
    medium_min_evidence = int(_num(confidence_cfg.get("medium_min_evidence")) or 4)

    if evidence_count >= high_min_evidence and abs(score) >= high_min_abs_score:
        confidence = "HIGH"
    elif evidence_count >= medium_min_evidence:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    return {
        **analysis,
        "recommendation_version": str(cfg.get("version", "recommendation-v2")),
        "quality_band": quality,
        "tactical_state": tactical,
        "system_action": action,
        "confidence": confidence,
        "rule_score": score,
        "tactical_score": score,
        "evidence_count": evidence_count,
        "evidence": evidence,
        "signals": signals,
        "risks": risks,
        "disclaimer": (
            "Tín hiệu phục vụ nghiên cứu và hỗ trợ ra quyết định, "
            "không phải khuyến nghị đầu tư cá nhân hóa."
        ),
    }
