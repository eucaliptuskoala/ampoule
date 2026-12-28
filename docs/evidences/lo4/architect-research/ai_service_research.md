# AI Service

Contents:

## Introduction

For the AI service, which would transfer the diagram into code, 3 layers would be needed:

- **Execution environments** where the code actually runs
- **Agent orchestration** - how the LLM drives the loop?
- **Deployment topology** - where does this service live?

---

## Execution environments

LLM itself is not able to run code or operate in a system - it is just a text transformer. So i order to perform actions it need an environment where the it can execute tools (functions like `read file`). There are different ways of managing it:

- **Docker containers** - the simplest approach. Builds a container with a custom image (Gradle, Maven, python, node, whatever) and executes code inside. The downside - container-escape vulnerabilities. One process shares the kernel with others on the host, which is fine for controlled internal deployments but dangerous if the “tenants” are fully untrusted.
- **MicroVMs (Firecracker)** - gold standard for cloud environments, highly popular for AI agent workloads. The best platforms deliver cold starts under 200ms, which is critical for agentic workflows where a single task might create and destroy dozens of sandboxes. Firecracker (open-sourced by AWS, used under the hood by Lambda) boots a lightweight VM in milliseconds with full kernel isolation. `E2B`, `Northflank`, and `Modal` all use microVM-based isolation.
- **Kata Containers** - is a container runtime for Docker and Kubernetes (which will be covered later). Normal Docker containers are usually sharing the same host. This is fine for ordinary deployment, however the code that is executed inside the container can be malicious, which is a security risk. Kata Container solves this issue by running a microVM inside, which is still fast, and completely isolates the execution environment
- **WebAssembly (WASM/WASI) -** third option for running isolated code in a sandboxed environment: near-zero startup latency for lighter runtimes, however is not yet stable.

Managed sandbox-as-a-service (cloud based, unlikely to be used for self-hosted variant but interesting for cloud-tier) options:

- **E2B** -  one of the best at at AI-first SDK design with Firecracker microVMs.
  - Pricing - [https://www.e2b.dev/pricing](https://www.e2b.dev/pricing) (offer start-up support)
- **Modal** - Python-centric workflows with gVisor isolation and massive autoscaling.
  - Pricing - [https://modal.com/pricing](https://modal.com/pricing)
- **Daytona** - AI infrastructure
  - Pricing - [https://www.daytona.io/pricing](https://www.daytona.io/pricing) (offer start-up support)

---

## Agent Orchestration

As mentioned before, all LLM does is receive and output text, so to generate code or perform actual action it uses *tool-use loop*: generate → run → observe output → decide next action.

To manage and configure this orchestration there are 2 options:

- **LangGraph** - python framework created on top of LangChain, which allows creating agent workflows: managing LLM calls and tool execution loop. The structure of the workflow is node-based: the whole flow is explicitly controlled.
- **AutoGen** - created by Microsoft, on high level does the same job as LangGraph, but relies on multiple ‘expert’ agent talking with each other (rather than following an exact flow).

---

## Deployment topology

In order to manage the deployment of AI Service as a whole, there are 3 options:

- **Docker container** using AWS for instance: EC2 instance with a containerized AI-Service, which would create a sandbox (container) for execution environment.
- **Kubernetes** - orchestration system for containers, a standard for production. Java backend, Python service and each execution environment will be managed by it. Has an inbuilt load balancing technologies and can manage multiple EC2 instances (Java and Python as Deployments, sandboxes as Jobs)

**Could services** (E2B, Daytona) would fit into any chosen approach - function to spin a sandbox would just be replaced with an API call.

---

## Ideal workflow

## Local development

- Orchestration - LangGraph
- Execution environment - Docker container
- LLM - API key

## Self-hosted enterprise

- Orchestration - LangGraph + request timeouts, max retry limits, proper error handling, and cleanup
- Execution environment - Docker siblings, managed by the client.
- LLM - configurable by the client

## Cloud tier

### Phase 1

- Orchestration - LangGraph
- Execution environment - Docker (ideally Kata Containers)
- LLM - API key

### Phase 2

- Orchestration - LangGraph
- Execution environment - Kubernetes Jobs
- LLM - API key

### Phase 3 (Cloud solutions)

- Orchestration - LangGraph + API
- Execution environment - cloud service (E2B/Modal/Daytona)
- LLM - API key

---

## Cloud deployment platforms

- **AWS** - large ecosystem, community resources. ECS (their simpler container orchestration, one step below Kubernetes) is very approachable. Downside: AWS's free tier gives 750 hours/month of a 1GB RAM instance, but only for 12 months - after that you pay for anything above the always-free tier limits.
- **GCP** - best fit long-term for an AI-heavy product. Great engineer's cloud - strong in data analytics, machine learning, and Kubernetes. One meaningful advantage: GCP's e2-micro is the only instance that stays free indefinitely after the trial period, and GCP's $300 credit covers 90 days and applies to any service, useful for testing GPU workloads or managed databases at no cost during evaluation.
- **Azure** makes the most sense if using the student credits or if the target are enterprise clients are Microsoft shops - Azure's exclusive OpenAI partnership and deep integration with the Microsoft 365 ecosystem are pulling entire organisations onto Azure. But for a student team starting fresh, it's the steepest learning curve of the three.

---

## **LLM API options**

Here's the full picture from cheapest to most capable, specifically relevant to your situation as students:

- **Google Gemini API free tier** - gives 1,500 requests/day for Flash and Flash-Lite models, no credit card, no expiration. Rate limits: from 5 to 15 requests per minute, cap of 250,000 tokens per minute. For development and testing this is fine.
- **DeepSeek** also has a free tier. DeepSeek V3.2 is among the cheapest high-quality options at $0.14/$0.28 per million tokens input/output, delivering quality scores rivalling much more expensive models.
- **Azure for Students** - $100 credit usable within 12 months on most Azure products, no credit card required, and access to Azure OpenAI.
- **GitHub Student Developer Pack** includes $50–100 in OpenAI API credits depending on the current promotion.

Gemini 2.5 Flash is extremely affordable, and DeepSeek V3.2, Gemini 2.5 Flash, and similar models consistently top value rankings.

- Gemini 1.5 Flash: $0.075/$0.30 per million tokens input/output — cheapest absolute option among major providers
- DeepSeek V3: $0.14/$0.28 per million tokens
- Claude Haiku 4.5: $1/$5 per million tokens — cheapest Anthropic model

For context on what this actually costs in practice: an agentic code generation run that writes 10 files, compiles twice, fixes errors, and zips — probably 50,000–150,000 tokens total. At Gemini Flash pricing that's roughly $0.01–0.05 per run. You can do a lot of testing for a few dollars.

### The practical flow

Local development and testing: **Gemini free tier**

For demos and early users: **Azure student credits** — $100 each, access to proper GPT-4 class models.
