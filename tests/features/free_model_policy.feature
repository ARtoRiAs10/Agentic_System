Feature: Free-tier-only model policy
  As a showcase owner I must never incur LLM charges.

  Scenario: The free router is accepted
    Given the model "openrouter/free"
    When I validate the model
    Then validation passes

  Scenario: A :free model id is accepted
    Given the model "google/gemma-4-31b-it:free"
    When I validate the model
    Then validation passes

  Scenario: A paid model is rejected
    Given the model "openai/gpt-4o"
    When I validate the model
    Then validation fails with a free-tier error

  Scenario: A model without the :free suffix is rejected
    Given the model "meta-llama/llama-3.3-70b-instruct"
    When I validate the model
    Then validation fails with a free-tier error

  Scenario: Missing API key falls back to mock mode
    Given no OPENROUTER_API_KEY is set
    When I create the default LLM client
    Then the client is in mock mode

  Scenario: Mock planner returns usable JSON
    Given a mock LLM client
    When I ask it to break a goal into tasks
    Then the reply is a JSON array of at least 3 tasks with valid types
