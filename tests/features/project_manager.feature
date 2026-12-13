Feature: Autonomous project manager
  A goal becomes tracked tasks that progress across sessions.

  Scenario: Initialising a project creates pending tasks
    Given a mock LLM client
    When I initialise a project with goal "Build a feedback widget"
    Then at least 3 pending tasks exist
    And the state file was written

  Scenario: A tick produces a status report
    Given an initialised project
    When I run one tick
    Then a status report exists
    And every task has been attempted once

  Scenario: A stalled task is replanned
    Given a task stalled for 3 sessions
    When stall correction runs
    Then the stalled task is retired
    And replacement tasks are added
    And the replanning is logged as a decision
