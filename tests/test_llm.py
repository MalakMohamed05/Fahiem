

import json
from pathlib import Path

from core.llm import generate_response


# =====================================================
# 1. FILE PATHS
# =====================================================

TESTS_DIR = Path(__file__).resolve().parent

DATASET_PATH = TESTS_DIR / "llm_test_cases.json"

RESULTS_PATH = TESTS_DIR / "llm_test_results.json"


# =====================================================
# 2. LOAD TEST CASES
# =====================================================

def load_test_cases():

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        test_cases = json.load(file)

    if not isinstance(test_cases, list):
        raise ValueError("Test dataset must be a JSON list.")

    return test_cases


# =====================================================
# 3. CHECK TEST RESULT
# =====================================================

def evaluate_response(expected, response):

    # Expected answer from FAQ
    if expected == "answer":

        answer_found = (
            response.answer.strip().upper() != "NOT_FOUND"
            and response.reason not in [
                "not_found_in_kb",
                "retrieval_error",
                "llm_api_error",
                "invalid_llm_response",
                "llm_validation_error"
            ]
        )

        has_sources = len(response.sources) > 0

        return (
            answer_found and has_sources,
            "Answer and sources returned successfully."
            if answer_found and has_sources
            else "Expected an FAQ answer with valid sources."
        )

    # Expected NOT_FOUND
    elif expected == "not_found":

        passed = (
            response.reason == "not_found_in_kb"
            and len(response.sources) == 0
            and response.needs_human is False
        )

        return (
            passed,
            "Correctly rejected unsupported information."
            if passed
            else "Expected NOT_FOUND with empty sources."
        )

    else:
        raise ValueError(f"Unknown expected behavior: {expected}")


# =====================================================
# 4. RUN TESTS
# =====================================================

def run_tests():

    print("\n================================")
    print("       FAHIEM LLM TESTING")
    print("================================\n")

    test_cases = load_test_cases()

    results = []

    passed_count = 0
    failed_count = 0

    for case in test_cases:

        test_id = case["id"]
        question = case["question"]
        expected = case["expected"]
        topic = case.get("topic", "Unknown")

        print(f"\n[{test_id}] {topic}")
        print(f"Question: {question}")

        try:

            response = generate_response(question)

            passed, message = evaluate_response(
                expected,
                response
            )

            response_data = response.model_dump()

        except Exception as error:

            passed = False
            message = f"Test execution error: {type(error).__name__}: {error}"

            response_data = None

        status = "PASS" if passed else "FAIL"

        if passed:
            passed_count += 1
        else:
            failed_count += 1

        print(f"Expected: {expected}")
        print(f"Status: {status}")
        print(f"Result: {message}")

        if response_data is not None:
            print(f"Answer: {response_data['answer']}")
            print(f"Sources: {response_data['sources']}")
            print(f"Needs Human: {response_data['needs_human']}")

        results.append({
            "id": test_id,
            "question": question,
            "topic": topic,
            "expected": expected,
            "status": status,
            "message": message,
            "response": response_data
        })

    # =============================================
    # 5. SAVE RESULTS
    # =============================================

    with open(RESULTS_PATH, "w", encoding="utf-8") as file:

        json.dump(
            results,
            file,
            ensure_ascii=False,
            indent=4
        )

    # =============================================
    # 6. FINAL SUMMARY
    # =============================================

    total = len(test_cases)

    success_rate = (
        (passed_count / total) * 100
        if total > 0
        else 0
    )

    print("\n================================")
    print("          TEST SUMMARY")
    print("================================")

    print(f"Total Tests: {total}")
    print(f"Tests Passed: {passed_count}")
    print(f"Tests Failed: {failed_count}")
    print(f"Success Rate: {success_rate:.2f}%")

    print("================================")

    print(f"\nResults saved to: {RESULTS_PATH}")


# =====================================================
# 7. MAIN
# =====================================================

if __name__ == "__main__":
    run_tests()

