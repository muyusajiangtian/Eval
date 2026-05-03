import json
import re
from typing import Dict, Any, List, Optional, Tuple
from app.models import MetricType
from app.adapters import ModelAdapterRegistry
from app.config import get_settings

settings = get_settings()


def exact_match_score(generated: str, expected: str) -> Tuple[float, str]:
    generated_clean = re.sub(r'\s+', ' ', generated.strip().lower())
    expected_clean = re.sub(r'\s+', ' ', expected.strip().lower())
    
    score = 1.0 if generated_clean == expected_clean else 0.0
    justification = (
        "Exact match" if score == 1.0 
        else f"Generated: '{generated_clean}' does not match expected: '{expected_clean}'"
    )
    
    return score, justification


async def llm_judge_score(
    generated: str, 
    expected: str, 
    prompt: str,
    judge_model: Optional[str] = None
) -> Tuple[float, str]:
    judge_model = judge_model or settings.JUDGE_MODEL
    
    judge_prompt = f"""你是一个公正的评分员。请根据期望输出来评估模型生成的回答的质量。

任务提示词: {prompt}

期望输出: {expected}

实际生成输出: {generated}

请从0.0到1.0之间给出一个评分，其中:
- 1.0: 完全符合期望，质量优秀
- 0.5: 部分符合，但有明显缺陷
- 0.0: 完全不符合或错误

只返回一个JSON格式的响应，格式如下:
{{
    "score": 0.8,
    "justification": "简要说明评分理由"
}}"""

    try:
        adapter_cls = ModelAdapterRegistry.get("openai")
        adapter = adapter_cls(model_name=judge_model)
        result = await adapter.generate(judge_prompt, max_tokens=500)
        
        output = result["output"]
        
        json_match = re.search(r'\{[\s\S]*\}', output)
        if json_match:
            json_str = json_match.group()
            parsed = json.loads(json_str)
            score = min(1.0, max(0.0, float(parsed.get("score", 0.0))))
            justification = parsed.get("justification", "评分完成")
            return score, justification
        
        return 0.0, f"无法解析LLM评分响应: {output}"
        
    except Exception as e:
        return 0.0, f"LLM评分时发生错误: {str(e)}"


async def score_result(
    metric_type: MetricType,
    generated_output: str,
    expected_output: str,
    prompt: str,
    **kwargs
) -> Tuple[float, str]:
    if metric_type == MetricType.EXACT_MATCH:
        return exact_match_score(generated_output, expected_output)
    elif metric_type == MetricType.LLM_JUDGE:
        return await llm_judge_score(
            generated_output, 
            expected_output, 
            prompt,
            judge_model=kwargs.get("judge_model")
        )
    else:
        raise ValueError(f"不支持的指标类型: {metric_type}")
