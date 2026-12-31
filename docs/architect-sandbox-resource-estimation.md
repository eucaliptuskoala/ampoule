# Estimating sandbox resources for Architect

**Open discussion, deferred.** This note records options and objections for a future review. No approach has been selected. The [PDP](pdp.md) and Cycle 3 scope remain unchanged.

When a user uploads a diagram, can Architect estimate how much memory, CPU time and process capacity a sandbox will need to build the generated project? How much would a better estimate save a company running Architect on its own infrastructure?

## What is known at each stage

In the [workflow ported to Ampoule](../agent/graph.py), the agent groups diagram components into stems, creates a sandbox and then generates the scaffold and source files. It writes files into the workspace as it goes. The intended boundary is that generated code executes exclusively inside the sandbox.

At upload time, the diagram is available but the final build configuration may still be unknown. By the first build, the project exists and the sandbox has already been provisioned. An estimate at that point could inform a retry or a change to the running session, but it comes too late to determine the initial allocation under the current workflow.

The [Cycle 2 experiments](cycles/02-docker-baseline.md) measured repeated builds of one Python fixture and one small offline Java project. Memory snapshots before and after execution miss the active JVM peak. Repeating the same project helps measure timing variation but provides little evidence about how requirements vary across different diagrams.

## Options discussed

### Choose a profile from diagram features

Count classes, methods, relationships and stems. Combine these with known framework or build-tool choices to select a predefined resource profile.

**Concern.** Rules cannot cover every project. A small Spring project with annotation processing and integration tests could need more resources than a much larger plain Java project. What information is consistently available at upload time, and how would we measure the cost of choosing the wrong profile?

### Inspect generated files before the build

The original proposal was to delay sandbox creation until after generation, then inspect source size, Gradle plugins, dependencies and test configuration. A variation would collect metadata incrementally inside the existing sandbox while keeping the current generation order.

**Concern.** Delaying sandbox creation changes the agent's workspace model. Keeping the whole project in the model context could make generation expensive. The current graph also tracks files in [application state](../agent/state.py). Storing files in application memory and sending them as model input are separate costs. How much code is retained, copied or sent on each turn? Could the agent work with summaries and selected files while keeping all execution inside the sandbox?

### Predict demand from prior builds

Possible methods include looking up similar projects, fitting a regression model or estimating an upper percentile of peak memory. A dataset could pair project characteristics with toolchain versions, resource limits, CPU time, peak memory, elapsed time and failure causes. A build stopped by a memory limit only reveals that the assigned budget was insufficient.

**Concern.** The team has experience with statistical models, but representative data is missing. For self-hosted customers, training, inference, extra packages, maintenance and compute all have a cost. Could training happen separately from deployment? How would a new installation make predictions without local history, and would estimates transfer between machines?

### Adapt after observing a build

Start with a bounded profile. If a build fails, distinguish a confirmed resource shortage from a compilation error before deciding whether to retry with more resources or ask the agent to edit code. The [current build step](../agent/graph.py) records nonzero exits as build errors.

**Concern.** A short-lived sandbox may finish before monitoring and adjustment can help. Would a fresh session and another build cost more than the initial saving? Which CPU, memory or process limits can the target runtime change while a session is running, and which changes require recreation? Changes to privileges and isolation policy are a separate open question with different security implications.

### Use orchestration-level recommendations

[Kubernetes Vertical Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/) provides a reference for recommendations based on historical resource use and incidents such as out-of-memory failures.

**Concern.** Individual generated projects may run only once. What recurring unit would have enough comparable history for useful recommendations? Would the operational cost make sense for customers who otherwise have no reason to run a cluster?

### Ask an LLM to review resource needs

An additional review could identify expensive build features or suggest a profile. Another option is to request structured metadata during an existing generation step.

**Concern.** Extra model calls add latency and token costs. How accurate would numerical estimates be compared with a simple fixed profile? Which features could be extracted directly, and how would the host enforce its own resource and privilege limits regardless of model output?

## Questions for a future scope discussion

- Is the goal to lower peak host usage, improve build success, shorten waiting time or reduce the cost per successful project? How much does an idle sandbox actually cost on a self-hosted machine?
- Would a small calibration experiment answer enough of the question? One possible design varies memory at fixed CPU, then CPU at fixed memory, across several fixed projects. It would record failures, peak memory and elapsed time alongside the cost of retries.
- Does this belong in Architect, a later Ampoule experiment or a revised PDP? What existing work would it displace within the available time?
