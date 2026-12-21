"""具身多模型路由的确定性教学示例；不连接真实机器人或设备。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    """路由输入：置信度、数据年龄和两种能力需求。"""
    confidence: float   # 有效范围为 [0,1]。
    age_ms: float       # 距观测采集的毫秒数。
    is_anomaly: bool    # 是否需要异常语义理解。
    needs_long_tail: bool  # 是否明确需要长尾大模型能力。


def route(obs, confidence_floor=0.75, max_age_ms=100):
    """先执行硬安全校验，再选择最小充分模型，并返回原因。"""
    if not 0.0 <= obs.confidence <= 1.0:
        return "safe_fallback", "invalid_confidence"
    if obs.age_ms > max_age_ms:
        return "safe_fallback", "stale_observation"
    if obs.confidence < confidence_floor:
        return "semantic_review", "low_confidence"
    if obs.needs_long_tail:
        return "long_tail_model", "capability_required"
    if obs.is_anomaly:
        return "semantic_model", "anomaly_understanding"
    return "resident_skill_model", "normal_fast_path"


def main():
    # 每个分支都有确定性断言，修改路由顺序时能够发现优先级回归。
    cases = [
        (Observation(0.9,10,False,False),"resident_skill_model"),
        (Observation(0.5,10,False,False),"semantic_review"),
        (Observation(0.9,500,False,False),"safe_fallback"),
        (Observation(0.9,10,True,False),"semantic_model"),
        (Observation(0.9,10,False,True),"long_tail_model"),
        (Observation(2.0,10,False,False),"safe_fallback"),
    ]
    for obs,expected in cases:
        model,reason = route(obs)
        assert model == expected, (obs,model,expected)
        print(model,reason)
    print(f"passed {len(cases)} deterministic routing cases")


if __name__ == "__main__":
    main()
