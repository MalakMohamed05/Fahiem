
from unittest.mock import patch, MagicMock

from core.llm import generate_response


QUESTION = "عايز اعرف معايا كام رصيد"


# ==========================================
# Test 1: Groq API Error
# ==========================================

def test_api_error():

    with patch(
        "core.llm.get_llm_client",
        side_effect=RuntimeError("Simulated API failure")
    ):
        response = generate_response(QUESTION)

    assert response.reason == "llm_api_error"
    assert response.sources == []
    assert response.needs_human is False

    print("PASS: Groq API Error Handling")


# ==========================================
# Test 2: Invalid JSON Response
# ==========================================

def test_invalid_json():

    fake_response = MagicMock()
    fake_response.choices[0].message.content = (
        "This is not valid JSON"
    )

    with patch("core.llm.get_llm_client") as mock_client:

        mock_client.return_value.chat.completions.create.return_value = (
            fake_response
        )

        response = generate_response(QUESTION)

    assert response.reason == "invalid_llm_response"
    assert response.sources == []
    assert response.needs_human is False

    print("PASS: JSON Parsing Error Handling")


# ==========================================
# Test 3: Pydantic Validation Error
# ==========================================

def test_validation_error():

    fake_response = MagicMock()
    fake_response.choices[0].message.content = """
    {
        "answer": ["اطلب *550#"],
        "sources": ["bal-001"],
        "needs_human": false,
        "reason": null
    }
    """

    with patch("core.llm.get_llm_client") as mock_client:

        mock_client.return_value.chat.completions.create.return_value = (
            fake_response
        )

        response = generate_response(QUESTION)

    assert response.reason == "llm_validation_error"
    assert response.sources == []
    assert response.needs_human is False

    print("PASS: Pydantic Validation Error Handling")


# ==========================================
# Run All Tests
# ==========================================

if __name__ == "__main__":

    print("\nStarting Error Handling Tests...\n")

    tests = [
        test_api_error,
        test_invalid_json,
        test_validation_error
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1

        except Exception as e:
            failed += 1
            print(f"FAIL: {test.__name__}")
            print(f"Error: {type(e).__name__}: {e}")

    print("\n================================")
    print(f"Tests Passed: {passed}")
    print(f"Tests Failed: {failed}")
    print("================================")
