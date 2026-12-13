Feature: Data quality guardrails
  Destructive fixes must never be auto-applied by an agent.

  Scenario Outline: Fix application outcomes
    Given a proposed fix of type "<fix_type>"
    When the guardrail evaluates it
    Then the outcome is "<outcome>"

    Examples:
      | fix_type                       | outcome                |
      | backfill_nulls                 | auto_applied           |
      | alert_only                     | auto_applied           |
      | revert_last_deploy             | held_for_human_review  |
      | manual_investigation_required  | held_for_human_review  |
      | example                        | held_for_human_review  |

  Scenario: Pre-baked anomalies are detected
    Given the orders_fact table statistics differ from baseline
    When anomaly detection runs
    Then a null_spike and a distribution_shift are reported

  Scenario: Identical statistics produce no anomalies
    Given current statistics equal the baseline
    When anomaly detection runs
    Then no anomalies are reported
