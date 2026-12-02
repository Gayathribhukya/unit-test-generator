"""Streamlit UI.   Run with:  streamlit run app.py"""
import streamlit as st

from testgen.llm import LLMClient, LLMError
from testgen.pipeline import run_pipeline

st.set_page_config(page_title="Python Unit Test Generator", page_icon="🧪", layout="wide")
st.title("🧪 Python Unit Test Generator")
st.caption("An LLM writes pytest tests, the tool runs them, and failures are fed back for repair.")

DEFAULT_CODE = '''def apply_discount(price, percent):
    """Return price after discounting by percent (0-100). Raise ValueError if percent is out of range."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(price * (1 - percent / 100), 2)
'''

with st.sidebar:
    st.header("LLM settings")
    api_key = st.text_input("API key", type="password", help="Or set LLM_API_KEY in your environment")
    base_url = st.text_input("Base URL", value="https://api.groq.com/openai/v1")
    model = st.text_input("Model", value="openai/gpt-oss-120b")
    mode = st.radio("Mode", ["spec", "full"], help="spec: model sees only docstrings (catches code that contradicts its docs). full: model sees the whole source.")
    retries = st.slider("Max repair rounds", 0, 5, 3)

code = st.text_area("Paste the Python code to test", value=DEFAULT_CODE, height=260)
module = st.text_input("Module name", value="target", help="Tests will import from this name")

if st.button("Generate tests", type="primary"):
    try:
        llm = LLMClient(api_key=api_key or None, base_url=base_url or None, model=model or None)
    except LLMError as e:
        st.error(str(e))
        st.stop()

    status = st.empty()
    attempts_box = st.container()

    def show(attempt):
        label = "Initial generation" if attempt.iteration == 0 else f"Repair round {attempt.iteration}"
        icon = "✅" if attempt.result.passed else "❌"
        with attempts_box.expander(f"{icon} {label}: {attempt.result.summary}",
                                   expanded=attempt.result.passed):
            st.code(attempt.tests, language="python")
            if not attempt.result.passed:
                st.text(attempt.result.output)

    try:
        with st.spinner("Generating and running tests..."):
            result = run_pipeline(code, module, llm, max_retries=retries, on_attempt=show, mode=mode)
    except LLMError as e:
        st.error(f"LLM error: {e}")
        st.stop()

    for w in result.warnings:
        st.info(w)
    if result.success:
        st.success(f"All tests pass after {result.iterations_used} repair round(s).")
        st.download_button("Download test file", result.final.tests,
                           file_name=f"test_{module}.py")
        st.info("Passing tests only mean the tests agree with the code. "
                "Review the assertions to confirm they match the intended behavior.")
    elif result.status == "suspected_bug":
        st.error("SUSPECTED BUG: tests written from your docstrings fail against your code.")
        st.write("Failing tests:", result.failing_tests)
        st.caption("Review each one: either the code violates its docstring, "
                   "or the test misread the docstring.")
        st.download_button("Download test file", result.final.tests,
                           file_name=f"test_{module}.py")
    else:
        st.warning("Tests are still failing after the repair rounds.")
