---
description: "Run the full 13-step Jira story workflow: /story OCEAN-1234 [lite] [deep-review] [REPO=<path>] [from=<n>] [until=<n>] [only=<n>] [release=vN] [review-rounds=2]"
agent: story-flow
subagent: false
---
story run $ARGUMENTS
