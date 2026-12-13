Feature: Product launch agent
  Content is drafted, reviewed, and scheduled without infinite loops.

  Scenario: Happy path schedules every item
    Given a mock LLM client
    When I run a launch for "FocusFlow"
    Then all 3 items are scheduled
    And every scheduled item has a confirmation id

  Scenario: Repeated rejection adapts then blocks
    Given a reviewer that always rejects
    When I run a launch for "FocusFlow"
    Then every item ends blocked
    And every item was adapted exactly once

  Scenario: Completed launches resume without rework
    Given a completed launch
    When I run the launch again
    Then all items remain scheduled
