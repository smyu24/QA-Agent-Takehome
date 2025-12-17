# Framework Analysis

## **Selected Framework:** LangChain

**Decision Rationale:** Flexibility, great orchestration capabilities, and wide open source communal support for a three-agent system with budget and time constraints.

---

## Framework Evaluation

### Considered Options

1. **Simular's Agent S**
   * **Pros:** Purpose-built for mobile UI automation, sophisticated state management
   * **Cons:** Potentially higher learning curve, less documentation for custom implementations
2. **Google's Agent Development Kit (ADK)**
   * **Pros:** Native Google integration, robust tooling ecosystem
   * **Cons:** Heavier framework, potentially overkill for a three-agent system
3. **LangChain**
   * **Pros:**
     * Lightweight and modular
     * Excellent LLM integration flexibility (can swap between models easily)
     * Strong community support and documentation
     * Native structured output support via Pydantic
     * Cost-effective for prototype development
   * **Cons:**
     * Less specialized for mobile automation (requires custom tooling)
     * Manual agent orchestration needed

---

## Decision Justification

### Technical Fit

Overall, I found Langchain's technical fit to be best for this use case. Langchain provided everything i was looking for in an agent framework (multi state agent control, effective built in functions to streamline development process, and finegrained control over development standards

---

## Trade-offs Acknowledged

**What I traded:**

* Agent S's native mobile automation patterns
* ADK's advanced reasoning capabilities
* Built-in retry mechanisms (had to implement custom `max_retries` logic)

---

## Link to Demo (Results and breakdowns are in Repo's test_results.json file): [https://1drv.ms/v/c/bd0245428f6046a4/IQCuuxjpsizeQaxSMqlBMkHGAfilbI8leuB511_B6Zz9dAA](https://1drv.ms/v/c/bd0245428f6046a4/IQCuuxjpsizeQaxSMqlBMkHGAfilbI8leuB511_B6Zz9dAA)
