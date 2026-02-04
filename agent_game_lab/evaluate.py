"""
Main evaluation script for GAIA benchmark
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import config
from agent import ReActAgent

logger = logging.getLogger(__name__)


def load_questions(file_path: Path) -> List[Dict[str, Any]]:
    """Load questions from JSONL file"""
    questions = []
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            questions.append(json.loads(line))
    return questions


def load_answers(file_path: Path) -> Dict[int, str]:
    """Load answers from JSONL file"""
    answers = {}
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            data = json.loads(line)
            answers[data['id']] = data['answer']
    return answers


def normalize_answer(answer: str) -> str:
    """Normalize answer for comparison"""
    if answer is None:
        return ""
    # Convert to string and strip whitespace
    answer = str(answer).strip()
    # Remove trailing periods if present
    if answer.endswith('.'):
        answer = answer[:-1].strip()
    return answer


def evaluate_answer(predicted: str, ground_truth: str) -> bool:
    """
    Evaluate if predicted answer matches ground truth

    Uses exact match after normalization (case-sensitive)
    """
    pred_norm = normalize_answer(predicted)
    gt_norm = normalize_answer(ground_truth)

    # Exact match (case-sensitive)
    if pred_norm == gt_norm:
        return True

    # Case-insensitive match as fallback
    if pred_norm.lower() == gt_norm.lower():
        return True

    return False


def run_evaluation(questions_file: Path, answers_file: Path,
                   output_dir: Path, start_idx: int = 0, end_idx: int = None,
                   question_ids: List[int] = None):
    """
    Run evaluation on GAIA dataset

    Args:
        questions_file: Path to questions JSONL file
        answers_file: Path to answers JSONL file
        output_dir: Directory to save results
        start_idx: Start index for questions (for partial evaluation)
        end_idx: End index for questions (None = all)
        question_ids: If set, only run these question IDs (overrides start_idx/end_idx)
    """
    # Load data
    questions = load_questions(questions_file)
    answers = load_answers(answers_file)

    if question_ids is not None:
        id_set = set(question_ids)
        questions = [q for q in questions if q["id"] in id_set]
    else:
        if end_idx is None:
            end_idx = len(questions)
        questions = questions[start_idx:end_idx]

    logger.info(f"Loaded {len(questions)} questions")
    logger.info(f"Loaded {len(answers)} answers")

    # Create output directory
    output_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = output_dir / f"run_{timestamp}"
    run_dir.mkdir(exist_ok=True)

    # Initialize agent
    agent = ReActAgent()

    # Results
    results = []
    correct = 0
    total = 0

    for i, question_data in enumerate(questions):
        question_id = question_data['id']
        question = question_data['Question']

        logger.info(f"\n{'='*80}")
        logger.info(f"Question {i+1}/{len(questions)} (ID: {question_id})")
        logger.info(f"Question: {question}")

        # Get ground truth
        ground_truth = answers.get(question_id)
        if ground_truth is None:
            logger.warning(f"No ground truth answer for question {question_id}")
            continue

        logger.info(f"Ground Truth: {ground_truth}")

        # Run agent
        try:
            result = agent.run(question, question_id=question_id)

            if result["success"]:
                predicted_answer = result["answer"]
                is_correct = evaluate_answer(predicted_answer, ground_truth)

                logger.info(f"Predicted: {predicted_answer}")
                logger.info(f"Correct: {is_correct}")

                if is_correct:
                    correct += 1
                total += 1

                # Save result
                result_data = {
                    "id": question_id,
                    "question": question,
                    "ground_truth": ground_truth,
                    "predicted": predicted_answer,
                    "correct": is_correct,
                    "iterations": result["iterations"],
                    "trace": result["trace"]
                }
            else:
                logger.error(f"Agent failed: {result.get('error')}")
                total += 1
                result_data = {
                    "id": question_id,
                    "question": question,
                    "ground_truth": ground_truth,
                    "predicted": None,
                    "correct": False,
                    "error": result.get("error"),
                    "iterations": result["iterations"],
                    "trace": result["trace"]
                }

            results.append(result_data)

            # Save individual trace
            trace_file = run_dir / f"trace_{question_id}.json"
            trace_data = result.get("trace", {})
            if trace_data:
                agent.save_trace(trace_data, trace_file)

        except Exception as e:
            import traceback
            logger.error(f"Exception during evaluation: {str(e)}", exc_info=True)
            total += 1
            error_trace = {
                "metadata": {
                    "question_id": question_id,
                    "question": question,
                    "start_time": datetime.now().isoformat(),
                    "end_time": datetime.now().isoformat(),
                    "success": False,
                    "error": str(e),
                    "error_type": type(e).__name__
                },
                "steps": [],
                "statistics": {}
            }
            results.append({
                "id": question_id,
                "question": question,
                "ground_truth": ground_truth,
                "predicted": None,
                "correct": False,
                "error": str(e),
                "trace": error_trace
            })
            # Save error trace
            trace_file = run_dir / f"trace_{question_id}.json"
            agent.save_trace(error_trace, trace_file)

        # Save intermediate results
        accuracy = (correct / total * 100) if total > 0 else 0
        logger.info(f"Current Accuracy: {correct}/{total} = {accuracy:.2f}%")

        # Save results after each question
        results_file = run_dir / "results.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump({
                "timestamp": timestamp,
                "total": total,
                "correct": correct,
                "accuracy": accuracy,
                "results": results
            }, f, indent=2, ensure_ascii=False)

    # Final summary
    accuracy = (correct / total * 100) if total > 0 else 0
    logger.info(f"\n{'='*80}")
    logger.info(f"FINAL RESULTS")
    logger.info(f"Total: {total}")
    logger.info(f"Correct: {correct}")
    logger.info(f"Accuracy: {accuracy:.2f}%")
    logger.info(f"Results saved to: {run_dir}")

    return {
        "total": total,
        "correct": correct,
        "accuracy": accuracy,
        "results": results,
        "output_dir": run_dir
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate GAIA Agent")
    parser.add_argument("--start", type=int, default=0, help="Start index")
    parser.add_argument("--end", type=int, default=None, help="End index")
    parser.add_argument("--question-ids", type=str, default=None,
                        help="Comma-separated question IDs (e.g. 0,9,11). Overrides --start/--end.")
    parser.add_argument("--questions", type=str, default="data/question.jsonl", help="Questions file path")
    parser.add_argument("--answers", type=str, default="data/answer.jsonl", help="Answers file path")
    parser.add_argument("--output", type=str, default="results", help="Output directory")

    args = parser.parse_args()

    questions_file = Path(args.questions)
    answers_file = Path(args.answers)
    output_dir = Path(args.output)
    question_ids = None
    if args.question_ids:
        question_ids = [int(x.strip()) for x in args.question_ids.split(",")]

    run_evaluation(questions_file, answers_file, output_dir,
                   args.start, args.end, question_ids)
