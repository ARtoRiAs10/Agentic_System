Feature: Benchmark harness
  Quality is measurable and regression-gated, offline in mock mode.

  Scenario: Golden cases are well formed
    Given the golden case file
    When cases are loaded
    Then at least 5 unique cases exist
    And every case has at least one check

  Scenario: Deterministic suite passes
    Given the deterministic golden cases
    When the deterministic suite runs
    Then every case passes

  Scenario: Mock LLM benchmark passes at zero cost
    Given mock mode
    When LLM golden cases run on "openrouter/free"
    Then every scored case passes
    And the recorded cost is 0.0
