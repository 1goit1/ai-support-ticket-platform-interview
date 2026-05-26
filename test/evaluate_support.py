"""
兼容入口脚本。

用途：
1. 保留“support”命名习惯，方便继续沿用旧的调用方式
2. 实际调用 `test/evaluate_rag.py` 的主逻辑

说明：
- 如果你只保留一个批量评测入口，优先使用 `python test/evaluate_rag.py`
"""

from evaluate_rag import main


if __name__ == "__main__":
    main()
