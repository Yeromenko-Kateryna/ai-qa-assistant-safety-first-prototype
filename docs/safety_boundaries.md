# Safety Boundaries and Invariants

These controls apply to specific prototype routes. The multi-agent workflow and its shared safety gates are target architecture.

## Implemented Routes

- **Mock CLI** builds a report from committed synthetic data. The renderer omits structured IDs, provenance, rationales, and diagnostics. The CLI checks the final Markdown for a byte limit and selected secret, traceback, and internal metadata patterns.
- **Text stub** applies length checks, redacts matching secret-like expressions, and flags recognized URL and instruction patterns. It constructs a typed result from sanitized text. English is the intended input language.
- **Fake-provider route** uses an injected fake to exercise prompt construction, draft parsing, selected secret-pattern checks, and structural and internal-reference validation.
- **Experimental one-shot** uses a built-in synthetic fixture. The CLI and callable runner require explicit opt-in before SDK readiness or construction. The SDK adapter also checks authorization before accessing a client. Configuration variables supply settings. Failed validation can report structural metadata, including declared schema paths with bounded indices and placeholders for unknown components.

The mock CLI requires no provider or SDK client. The experimental one-shot returns its own status and does not fall back to mock output. The readiness smoke helper checks key presence and SDK import availability without constructing a client or sending a request.

## Limits

- Pattern checks cover selected forms of sensitive text. The prototype has no language detector or general prompt-injection guarantee.
- Provenance and reference checks cover typed structure and internal dependencies. Validation against actual source segments and VERBATIM text remains deferred.
- The mock CLI composes the renderer and Markdown checks. A mandatory presentation gate across all output routes remains a target requirement.
- The mock report shows Summary, Requirements, and Acceptance Criteria. Other typed arrays are outside that presentation scope.
