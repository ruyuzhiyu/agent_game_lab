"""
Answer post-processing utilities
Automatically fix common formatting issues
"""
import re


def post_process_answer(answer: str, question: str = "") -> str:
    """
    Post-process answer to fix common formatting issues

    Args:
        answer: Raw answer from agent
        question: Original question (for context)

    Returns:
        Processed answer
    """
    if not answer:
        return answer

    # Remove common prefixes
    prefixes_to_remove = [
        "The answer is: ",
        "The answer is ",
        "Answer: ",
        "The result is: ",
        "The result is ",
        "Result: ",
        "The final answer is: ",
        "The final answer is ",
    ]

    for prefix in prefixes_to_remove:
        if answer.startswith(prefix):
            answer = answer[len(prefix):]

    # Remove trailing periods (unless it's part of abbreviation)
    if answer.endswith('.') and not answer.endswith('..'):
        # Check if it's not an abbreviation (like "Dr." or "Inc.")
        words = answer.split()
        if len(words) > 1 or len(words[0]) > 3:
            answer = answer[:-1].strip()

    # Fix common separator issues
    # Add space after comma if missing (but not in numbers)
    answer = re.sub(r',(?=[^\s\d])', ', ', answer)

    # Add space after semicolon if missing
    answer = re.sub(r';(?=\S)', '; ', answer)

    # Fix multiple spaces
    answer = re.sub(r'\s+', ' ', answer)

    # Trim
    answer = answer.strip()

    # Check for specific patterns in question
    question_lower = question.lower()

    # If question asks for comma-separated, ensure proper spacing
    if 'comma' in question_lower and 'separated' in question_lower:
        # Ensure space after commas
        parts = [p.strip() for p in answer.split(',')]
        answer = ', '.join(parts)

    # If question asks for semicolon-separated, ensure proper spacing
    if 'semicolon' in question_lower and 'separated' in question_lower:
        # Ensure space after semicolons
        parts = [p.strip() for p in answer.split(';')]
        answer = '; '.join(parts)

    return answer


def validate_answer_format(answer: str, question: str) -> tuple[bool, str]:
    """
    Validate answer format against question requirements

    Returns:
        (is_valid, error_message)
    """
    question_lower = question.lower()

    # Check for truncation
    if answer.endswith('...'):
        return False, "Answer appears to be truncated"

    # Check date format if requested
    if 'format:' in question_lower and 'mm/dd/yy' in question_lower:
        # Should be MM/DD/YY format
        if not re.match(r'^\d{2}/\d{2}/\d{2}$', answer):
            return False, f"Date format should be MM/DD/YY, got: {answer}"

    # Check for comma-separated format
    if 'comma' in question_lower and 'separated' in question_lower:
        if ',' in answer and not re.search(r',\s', answer):
            return False, "Comma-separated list should have space after comma"

    # Check for semicolon-separated format
    if 'semicolon' in question_lower and 'separated' in question_lower:
        if ';' in answer and not re.search(r';\s', answer):
            return False, "Semicolon-separated list should have space after semicolon"

    return True, ""


def extract_answer_from_text(text: str) -> str:
    """
    Extract the actual answer from text that might contain explanation

    Useful when model adds extra context despite instructions
    """
    # Try to find patterns like "The answer is X"
    patterns = [
        r'(?:the\s+)?(?:final\s+)?answer\s+is:?\s*(.+?)(?:\.|$)',
        r'(?:the\s+)?(?:final\s+)?result\s+is:?\s*(.+?)(?:\.|$)',
        r'answer:\s*(.+?)(?:\.|$)',
    ]

    text_lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, text_lower, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    # If no pattern found, return original
    return text.strip()



