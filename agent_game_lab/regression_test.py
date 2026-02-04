"""
回归测试脚本 - 确保V1.0的成功题目不被破坏
每次修改代码后必须运行此测试
"""
import json
import subprocess
import re
from pathlib import Path


# V1.0成功的题目
V1_SUCCESS_QUESTIONS = [0, 9, 11, 13, 17, 19, 24, 25, 28, 37]

# V1.0的正确答案
V1_CORRECT_ANSWERS = {
    0: "34689",
    9: "beta geometric",
    11: "Harbinger, Tidal",
    13: "Alfonso Visconti",
    17: "FunkMonk",
    19: "Bravo",
    24: "Louvrier",
    25: "900000",
    28: "Holabird",
    37: "90"
}


def normalize_answer(answer: str) -> str:
    """标准化答案用于比较"""
    if not answer:
        return ""
    answer = str(answer).lower().strip()
    answer = re.sub(r'\s+', ' ', answer)
    answer = re.sub(r'[^\w\s,;./-]', '', answer)
    return answer


def run_regression_test():
    """运行回归测试"""
    print("=" * 80)
    print("V1.0 REGRESSION TEST")
    print("=" * 80)
    print(f"Testing {len(V1_SUCCESS_QUESTIONS)} questions that succeeded in V1.0")
    print(f"Questions: {V1_SUCCESS_QUESTIONS}")
    print()

    # 运行评估（仅运行 V1.0 成功题目）
    questions_str = ",".join(map(str, V1_SUCCESS_QUESTIONS))
    cmd = f"python evaluate.py --question-ids {questions_str}"

    print(f"Running: {cmd}")
    print()

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

    if result.returncode != 0:
        print("❌ Evaluation failed!")
        print(result.stderr)
        return False

    # 查找最新的结果文件
    results_dir = Path("results")
    if not results_dir.exists():
        print("❌ Results directory not found!")
        return False

    result_files = list(results_dir.glob("*/results.json"))
    if not result_files:
        print("❌ No result files found!")
        return False

    latest_result = max(result_files, key=lambda p: p.stat().st_mtime)

    print(f"Reading results from: {latest_result}")
    print()

    # 读取结果
    with open(latest_result, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 检查每个题目
    passed = 0
    failed = 0
    failed_questions = []

    print("Results:")
    print("-" * 80)

    for result in data["results"]:
        q_id = result["id"]
        predicted = result.get("predicted", "")
        correct = result.get("correct", False)

        expected = V1_CORRECT_ANSWERS[q_id]

        # 双重检查：使用标准化比较
        normalized_pred = normalize_answer(predicted)
        normalized_exp = normalize_answer(expected)
        is_correct = correct or (normalized_pred == normalized_exp)

        status = "✅ PASS" if is_correct else "❌ FAIL"
        print(f"Q{q_id}: {status}")
        print(f"  Expected: {expected}")
        print(f"  Got:      {predicted}")

        if is_correct:
            passed += 1
        else:
            failed += 1
            failed_questions.append(q_id)
        print()

    # 总结
    print("=" * 80)
    print("REGRESSION TEST SUMMARY")
    print("=" * 80)
    print(f"Total:  {len(V1_SUCCESS_QUESTIONS)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Success Rate: {passed}/{len(V1_SUCCESS_QUESTIONS)} = {passed/len(V1_SUCCESS_QUESTIONS)*100:.1f}%")
    print()

    if failed > 0:
        print("❌ REGRESSION TEST FAILED!")
        print(f"Failed questions: {failed_questions}")
        print()
        print("⚠️  WARNING: Your changes have broken V1.0 successful questions!")
        print("⚠️  You must fix these issues before proceeding.")
        print()
        print("Recommended actions:")
        print("1. Review the changes you made")
        print("2. Check if Prompt changes affected these questions")
        print("3. Verify tool modifications didn't introduce bugs")
        print("4. Consider reverting to V1.0 and trying a different approach")
        print()
        print("To revert to V1.0:")
        print("  python backup_version.py list")
        print("  python backup_version.py restore <backup_dir>")
        return False
    else:
        print("✅ REGRESSION TEST PASSED!")
        print("All V1.0 successful questions still work correctly.")
        print("Safe to proceed with V2.0 development.")
        return True


if __name__ == "__main__":
    success = run_regression_test()
    exit(0 if success else 1)
