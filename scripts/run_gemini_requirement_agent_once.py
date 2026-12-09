# No module-level imports of google.genai, google.auth, google.adk, or app.agent are allowed.
# No module-level env var reads or executable statements.

DIAGNOSTIC_PRINT_KEYS = (
    "diagnostic_status",
    "failure_phase",
    "safe_error_code",
    "root_type",
    "missing_top_level_keys",
    "invalid_field_paths",
    "safe_expected_type_names",
    "schema_error_types",
    "schema_error_type_counts",
    "provenance_rule_failed",
    "semantic_rule_failed",
    "payload_values_printed",
)


def format_safe_diagnostic_lines(summary: dict) -> list[str]:
    """Formats whitelisted diagnostic fields into safe output lines."""
    lines = []
    if not summary.get("diagnostics_included", False):
        return lines
    for key in DIAGNOSTIC_PRINT_KEYS:
        if key in summary:
            label = key.replace("_", " ").capitalize()
            lines.append(f"{label}: {summary[key]}")
    return lines


def is_git_status_clean(status_stdout: str) -> bool:
    """Classifies if git status is clean.

    Returns True if the output consists only of the branch header line (or is empty),
    and contains no modified, deleted, staged, or untracked file entries.
    """
    lines = [line.strip() for line in status_stdout.splitlines() if line.strip()]
    if not lines:
        return True
    for line in lines:
        if not line.startswith("##"):
            return False
    return True


def check_env_vars(environ) -> tuple[bool, str]:
    """Verify that GEMINI_API_KEY and GEMINI_MODEL_NAME are configured."""
    if not environ.get("GEMINI_API_KEY", "").strip():
        return False, "Error: GEMINI_API_KEY environment variable is not set."
    if not environ.get("GEMINI_MODEL_NAME", "").strip():
        return False, "Error: GEMINI_MODEL_NAME environment variable is not set."
    return True, ""


class CountingClientWrapper:
    """Wraps a Gemini client adapter to count the number of generate_content calls."""

    def __init__(self, target_client):
        self.target_client = target_client
        self.count = 0

    def generate_content(self, model_name: str, prompt: str) -> object:
        self.count += 1
        return self.target_client.generate_content(model_name, prompt)


def execute_request(
    environ, import_genai, client_adapter_class=None, *, allow_experimental_gemini: bool = False
) -> dict:
    """Executes the single synthetic Gemini API request using dependency injection.

    Returns a dict summary containing safety metadata without secrets/payload text.
    """
    summary = {
        "api_key_present": False,
        "model_name_present": False,
        "model_configured": False,
        "sdk_readiness": False,
        "request_attempted": False,
        "request_count": 0,
        "stage_status": "FAILED",
        "error_code": "AGENT_PROVIDER_FAILED",
        "committed_output_exists": False,
        "requirement_count": 0,
        "acceptance_criteria_count": 0,
        "business_rules_count": 0,
        "ambiguities_count": 0,
        "missing_information_count": 0,
        "assumptions_count": 0,
        "diagnostics_included": False,
    }

    summary["api_key_present"] = "GEMINI_API_KEY" in environ
    summary["model_name_present"] = "GEMINI_MODEL_NAME" in environ

    if allow_experimental_gemini is not True:
        summary["error_code"] = "GEMINI_OPT_IN_REQUIRED"
        return summary

    # 1. Check environment variables
    env_ok, _ = check_env_vars(environ)
    if not env_ok:
        summary["error_code"] = "AGENT_PROVIDER_FAILED"
        return summary

    # 2. Check SDK readiness via lazy import
    try:
        import_genai()
        summary["sdk_readiness"] = True
    except ImportError:
        summary["error_code"] = "AGENT_PROVIDER_FAILED"
        return summary

    summary["model_configured"] = True

    # 3. Import and run validation/safety
    from app.input_safety import sanitize_requirement_text
    from app.gemini_requirement_agent_provider import GeminiRequirementAgentProvider
    from app.requirement_agent_provider import run_requirement_agent_with_provider, RequirementAgentProvider
    import app.requirement_agent_prompt as requirement_agent_prompt
    from app.domain_models import StageStatus

    # Built-in synthetic input fixtures:
    # Fixture A (Gate I): "The system shall display a system status indicator."
    # Fixture B (Gate J active default):
    synthetic_input = (
        "The system shall store transaction records in a secure database. "
        "The system must allow authorized users to retrieve stored transaction records."
    )
    try:
        sanitized_input = sanitize_requirement_text(synthetic_input)
    except Exception:
        summary["error_code"] = "AGENT_PROVIDER_FAILED"
        return summary

    # Local adapter class to bridge Gemini provider to requirement pipeline
    class PromptProviderAdapter(RequirementAgentProvider):
        def __init__(self, prompt_provider):
            self.prompt_provider = prompt_provider
            self.captured_draft = None

        def generate_draft(self, sanitized_input_env) -> str:
            prompt = requirement_agent_prompt.build_requirement_agent_prompt(sanitized_input_env)
            self.captured_draft = self.prompt_provider.generate_draft_from_prompt(prompt)
            return self.captured_draft

    counting_client = None
    try:
        api_key = environ["GEMINI_API_KEY"]
        model_name = environ["GEMINI_MODEL_NAME"]

        if client_adapter_class:
            client = client_adapter_class(api_key=api_key)
        else:
            from app.gemini_sdk_client_adapter import GeminiSdkClientAdapter
            client = GeminiSdkClientAdapter(
                api_key=api_key, allow_experimental_gemini=allow_experimental_gemini
            )

        counting_client = CountingClientWrapper(client)
        provider = GeminiRequirementAgentProvider(client=counting_client, model_name=model_name)
        wrapper = PromptProviderAdapter(provider)

        result = run_requirement_agent_with_provider(sanitized_input, wrapper)

        summary["stage_status"] = result.status.name if hasattr(result.status, "name") else str(result.status)
        summary["error_code"] = result.error_code

        if result.status == StageStatus.SUCCESS:
            summary["committed_output_exists"] = result.committed_output is not None
            if result.committed_output:
                if hasattr(result.committed_output, "requirements"):
                    summary["requirement_count"] = len(result.committed_output.requirements)
                if hasattr(result.committed_output, "acceptance_criteria"):
                    summary["acceptance_criteria_count"] = len(result.committed_output.acceptance_criteria)
                if hasattr(result.committed_output, "business_rules"):
                    summary["business_rules_count"] = len(result.committed_output.business_rules)
                if hasattr(result.committed_output, "ambiguities"):
                    summary["ambiguities_count"] = len(result.committed_output.ambiguities)
                if hasattr(result.committed_output, "missing_information"):
                    summary["missing_information_count"] = len(result.committed_output.missing_information)
                if hasattr(result.committed_output, "assumptions"):
                    summary["assumptions_count"] = len(result.committed_output.assumptions)
        else:
            summary["committed_output_exists"] = False

        # Add diagnostic integration only for draft-level failures
        draft_level_failures = {
            "AGENT_DRAFT_NOT_JSON",
            "AGENT_DRAFT_ROOT_NOT_OBJECT",
            "AGENT_DRAFT_VALIDATION_FAILED",
            "AGENT_DRAFT_UNSAFE_CONTENT",
        }
        captured_draft = getattr(wrapper, "captured_draft", None)
        if (
            isinstance(captured_draft, str)
            and len(captured_draft.strip()) > 0
            and result.error_code in draft_level_failures
        ):
            from app.agent_draft_diagnostics import diagnose_agent_draft
            diag = diagnose_agent_draft(captured_draft)
            summary["diagnostics_included"] = True
            if diag.failure_phase == "UNSAFE":
                summary["failure_phase"] = "UNSAFE"
                summary["safe_error_code"] = "AGENT_DRAFT_UNSAFE_CONTENT"
                summary["payload_values_printed"] = False
            else:
                summary["diagnostic_status"] = diag.diagnostic_status
                summary["failure_phase"] = diag.failure_phase
                summary["safe_error_code"] = diag.safe_error_code
                summary["root_type"] = diag.root_type
                summary["missing_top_level_keys"] = diag.missing_top_level_keys
                summary["invalid_field_paths"] = diag.invalid_field_paths
                summary["safe_expected_type_names"] = diag.safe_expected_type_names
                summary["schema_error_types"] = diag.schema_error_types
                summary["schema_error_type_counts"] = diag.schema_error_type_counts
                summary["provenance_rule_failed"] = diag.provenance_rule_failed
                summary["semantic_rule_failed"] = diag.semantic_rule_failed
                summary["payload_values_printed"] = diag.payload_values_printed

    except Exception:
        summary["stage_status"] = "FAILED"
        summary["error_code"] = "AGENT_PROVIDER_FAILED"

    # Update actual generate_content calls using the wrapper
    if counting_client is not None:
        summary["request_count"] = counting_client.count
        summary["request_attempted"] = counting_client.count > 0

    return summary


def main(argv=None):
    import argparse
    import os
    import sys
    import subprocess

    parser = argparse.ArgumentParser(
        description="Experimental Gemini one-shot for a built-in synthetic fixture.",
        allow_abbrev=False,
    )
    parser.add_argument("--allow-experimental-gemini", action="store_true")
    args = parser.parse_args(argv)
    if not args.allow_experimental_gemini:
        sys.exit("Experimental Gemini execution requires explicit opt-in.")

    # Verify git status
    try:
        git_res = subprocess.run(
            ["git", "status", "--short", "--branch"],
            capture_output=True,
            text=True,
            check=True
        )
        clean = is_git_status_clean(git_res.stdout)
        if clean:
            print("Initial git status: clean")
        else:
            print("Initial git status: dirty")
            print("Error: Git working tree is dirty. Execution aborted.")
            sys.exit(1)
    except Exception:
        print("Error: unable to check git status. Execution aborted.")
        sys.exit(1)

    def lazy_import_genai():
        from google import genai
        return genai

    summary = execute_request(
        os.environ, lazy_import_genai, allow_experimental_gemini=args.allow_experimental_gemini
    )

    print("\n--- Execution Summary ---")
    print(f"GEMINI_API_KEY present: {summary['api_key_present']}")
    print(f"GEMINI_MODEL_NAME present: {summary['model_name_present']}")
    print(f"Model configured: {summary['model_configured']}")
    print(f"SDK readiness via guarded path: {summary['sdk_readiness']}")
    print(f"Request attempted: {summary['request_attempted']}")
    print(f"Request count: {summary['request_count']}")
    print(f"StageResult.status: {summary['stage_status']}")
    print(f"StageResult.error_code: {summary['error_code']}")
    print(f"committed_output exists: {summary['committed_output_exists']}")
    print(f"Requirement count: {summary['requirement_count']}")
    print(f"Acceptance criteria count: {summary['acceptance_criteria_count']}")
    print(f"Business rules count: {summary['business_rules_count']}")
    print(f"Ambiguities count: {summary['ambiguities_count']}")
    print(f"Missing information count: {summary['missing_information_count']}")
    print(f"Assumptions count: {summary['assumptions_count']}")
    print(f"Diagnostics included: {summary.get('diagnostics_included', False)}")
    for line in format_safe_diagnostic_lines(summary):
        print(line)
    print("-------------------------")

    try:
        git_res_final = subprocess.run(
            ["git", "status", "--short", "--branch"],
            capture_output=True,
            text=True,
            check=True
        )
        final_clean = is_git_status_clean(git_res_final.stdout)
        if final_clean:
            print("\nFinal git status: clean")
        else:
            print("\nFinal git status: dirty")
    except Exception:
        print("\nError: unable to check git status.")

    if not summary["model_configured"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
