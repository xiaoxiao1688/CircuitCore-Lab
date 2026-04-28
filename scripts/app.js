(() => {
  const state = {
    title: "Circuit Backend Lab",
    description: "",
    nodes: [],
    components: [],
    levels: [],
    activeLevelId: null,
    selectedComponentId: null,
    pendingNodeId: null,
    placedComponents: [],
    inventoryRemaining: {},
    analysis: null,
    validation: null,
    instanceSeed: 0,
  };

  const refs = {
    projectDescription: document.querySelector("#project-description"),
    levelList: document.querySelector("#level-list"),
    levelTitle: document.querySelector("#level-title"),
    levelDescription: document.querySelector("#level-description"),
    goalList: document.querySelector("#goal-list"),
    paletteList: document.querySelector("#palette-list"),
    placementHint: document.querySelector("#placement-hint"),
    wireLayer: document.querySelector("#wire-layer"),
    nodeLayer: document.querySelector("#node-layer"),
    componentLayer: document.querySelector("#component-layer"),
    simulateButton: document.querySelector("#simulate-button"),
    resetButton: document.querySelector("#reset-button"),
    feedbackBadge: document.querySelector("#feedback-badge"),
    feedbackSummary: document.querySelector("#feedback-summary"),
    feedbackPass: document.querySelector("#feedback-pass"),
    feedbackFail: document.querySelector("#feedback-fail"),
    analysisMetrics: document.querySelector("#analysis-metrics"),
    analysisBranches: document.querySelector("#analysis-branches"),
    placedList: document.querySelector("#placed-list"),
  };

  refs.simulateButton.addEventListener("click", runBackendSimulation);
  refs.resetButton.addEventListener("click", () => loadLevel(getActiveLevel()));

  bootstrap().catch((error) => {
    renderFallbackError(`Bootstrap failed: ${error.message}`);
  });

  async function bootstrap() {
    const response = await fetch("/api/bootstrap");
    const payload = await response.json();
    if (!payload.ok) {
      throw new Error(payload.error || "Backend bootstrap failed.");
    }

    state.title = payload.title;
    state.description = payload.description || "";
    state.nodes = payload.nodes || [];
    state.components = payload.components || [];
    state.levels = payload.levels || [];
    state.activeLevelId = state.levels[0]?.id || null;

    document.title = state.title;
    refs.projectDescription.textContent = state.description;

    renderLevelList();
    renderNodes();
    loadLevel(getActiveLevel());
  }

  function getActiveLevel() {
    return state.levels.find((level) => level.id === state.activeLevelId) || state.levels[0];
  }

  function getComponentDefinition(componentId) {
    return state.components.find((component) => component.id === componentId);
  }

  function loadLevel(level) {
    if (!level) {
      return;
    }

    state.activeLevelId = level.id;
    state.selectedComponentId = null;
    state.pendingNodeId = null;
    state.placedComponents = [];
    state.inventoryRemaining = { ...level.inventory };
    state.analysis = null;
    state.validation = null;
    state.instanceSeed = 0;

    refs.levelTitle.textContent = level.title;
    refs.levelDescription.textContent = level.description;
    refs.goalList.innerHTML = level.goals.map((goal) => `<li>${goal}</li>`).join("");
    refs.placementHint.textContent = "Select one component, then click two nodes to place it.";

    renderLevelList();
    renderPalette();
    renderBoard();
    renderPlacedList();
    renderResults({
      analysis: { summary: "No backend run yet.", metrics: [], branches: [] },
      validation: {
        passed: false,
        summary: "Build a circuit first, then click Run Backend.",
        passItems: [],
        failItems: ["No backend validation has been executed for this level yet."],
      },
    });
  }

  function renderLevelList() {
    refs.levelList.innerHTML = "";
    state.levels.forEach((level) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `level-card ${level.id === state.activeLevelId ? "active" : ""}`;
      button.innerHTML = `<strong>${level.title}</strong><p>${level.description}</p>`;
      button.addEventListener("click", () => loadLevel(level));
      refs.levelList.appendChild(button);
    });
  }

  function renderPalette() {
    const level = getActiveLevel();
    refs.paletteList.innerHTML = "";

    Object.keys(level.inventory).forEach((componentId) => {
      const definition = getComponentDefinition(componentId);
      const remaining = state.inventoryRemaining[componentId] ?? 0;
      const card = document.createElement("div");
      card.className = "palette-card";
      card.innerHTML = `
        <strong>${definition.name}</strong>
        <p>${definition.description}</p>
        <p>Remaining: ${remaining}</p>
      `;

      const button = document.createElement("button");
      button.type = "button";
      button.className = state.selectedComponentId === componentId ? "selected" : "";
      button.textContent = state.selectedComponentId === componentId ? "Selected" : "Select";
      button.disabled = remaining <= 0;
      button.addEventListener("click", () => {
        state.selectedComponentId = componentId;
        state.pendingNodeId = null;
        refs.placementHint.textContent = `${definition.name} selected. Click a start node and an end node.`;
        renderPalette();
        renderBoard();
      });

      card.appendChild(button);
      refs.paletteList.appendChild(card);
    });
  }

  function renderNodes() {
    refs.nodeLayer.innerHTML = "";
    state.nodes.forEach((node) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "node";
      button.style.left = `${node.x}px`;
      button.style.top = `${node.y}px`;
      button.dataset.nodeId = node.id;
      button.innerHTML = `<span>${node.label}</span>`;
      button.addEventListener("click", () => handleNodeClick(node.id));
      refs.nodeLayer.appendChild(button);
    });
  }

  function handleNodeClick(nodeId) {
    if (!state.selectedComponentId) {
      refs.placementHint.textContent = "Select a component before clicking nodes.";
      return;
    }

    if (!state.pendingNodeId) {
      state.pendingNodeId = nodeId;
      refs.placementHint.textContent = `Start node ${nodeId} selected. Click the end node.`;
      renderBoard();
      return;
    }

    if (state.pendingNodeId === nodeId) {
      refs.placementHint.textContent = "Start node and end node must be different.";
      return;
    }

    const componentId = state.selectedComponentId;
    const definition = getComponentDefinition(componentId);
    const remaining = state.inventoryRemaining[componentId] ?? 0;
    if (remaining <= 0) {
      refs.placementHint.textContent = "No remaining inventory for this component.";
      return;
    }

    state.instanceSeed += 1;
    state.placedComponents.push({
      instanceId: `${componentId}-${state.instanceSeed}`,
      componentId,
      name: definition.name,
      fromNode: state.pendingNodeId,
      toNode: nodeId,
      parameters: { ...definition.defaultParameters },
      state: componentId === "switch" ? { closed: Boolean(definition.defaultParameters.closed) } : {},
    });

    state.inventoryRemaining[componentId] = remaining - 1;
    state.pendingNodeId = null;
    state.analysis = null;
    state.validation = null;

    refs.placementHint.textContent = `${definition.name} placed. Continue building or run the backend analysis.`;
    renderPalette();
    renderBoard();
    renderPlacedList();
  }

  async function runBackendSimulation() {
    const level = getActiveLevel();
    const response = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        levelId: level.id,
        placedComponents: state.placedComponents,
      }),
    });

    const payload = await response.json();
    if (!payload.ok) {
      renderFallbackError(payload.error || "Backend simulation failed.");
      return;
    }

    state.analysis = payload.analysis;
    state.validation = payload.validation;
    renderResults(payload);
    renderBoard();
    renderPlacedList();
  }

  function renderResults(payload) {
    const analysis = payload.analysis || { summary: "", metrics: [], branches: [] };
    const validation = payload.validation || { passed: false, summary: "", passItems: [], failItems: [] };

    refs.feedbackBadge.textContent = validation.passed ? "PASS" : "FAIL";
    refs.feedbackBadge.className = `badge ${validation.passed ? "pass" : "fail"}`;
    refs.feedbackSummary.textContent = validation.summary || analysis.summary || "No result.";

    refs.feedbackPass.innerHTML = validation.passItems?.length
      ? validation.passItems.map((item) => `<li>${item}</li>`).join("")
      : "<li>No passing checks yet.</li>";

    refs.feedbackFail.innerHTML = validation.failItems?.length
      ? validation.failItems.map((item) => `<li>${item}</li>`).join("")
      : "<li>No failing checks.</li>";

    refs.analysisMetrics.innerHTML = "";
    (analysis.metrics || []).forEach((metric) => {
      const block = document.createElement("div");
      block.className = "metric";
      block.innerHTML = `<strong>${metric.value}</strong><div>${metric.label}</div>`;
      refs.analysisMetrics.appendChild(block);
    });

    refs.analysisBranches.innerHTML = "";
    if (analysis.summary) {
      const summaryItem = document.createElement("li");
      summaryItem.innerHTML = `<strong>Summary</strong><div>${analysis.summary}</div>`;
      refs.analysisBranches.appendChild(summaryItem);
    }

    (analysis.branches || []).forEach((branch) => {
      const item = document.createElement("li");
      item.innerHTML = `
        <strong>${branch.label}</strong>
        <div>${branch.explanation}</div>
        <div>Current: ${branch.current} A | Resistance: ${branch.resistance} ohm</div>
        <div>Path: ${branch.pathNodes.join(" -> ")}</div>
      `;
      refs.analysisBranches.appendChild(item);
    });

    (analysis.warnings || []).forEach((warning) => {
      const item = document.createElement("li");
      item.innerHTML = `<strong>Warning</strong><div>${warning}</div>`;
      refs.analysisBranches.appendChild(item);
    });
  }

  function renderBoard() {
    refs.wireLayer.innerHTML = "";
    refs.componentLayer.innerHTML = "";

    const errorComponents = new Set(state.validation?.errorComponents || []);
    const errorNodes = new Set(state.validation?.errorNodes || []);

    state.nodes.forEach((node) => {
      const nodeEl = refs.nodeLayer.querySelector(`[data-node-id="${node.id}"]`);
      if (!nodeEl) {
        return;
      }
      nodeEl.classList.toggle("selected", node.id === state.pendingNodeId);
      nodeEl.classList.toggle("error", errorNodes.has(node.id));
    });

    state.placedComponents.forEach((component) => {
      const fromNode = state.nodes.find((node) => node.id === component.fromNode);
      const toNode = state.nodes.find((node) => node.id === component.toNode);
      if (!fromNode || !toNode) {
        return;
      }

      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", String(fromNode.x));
      line.setAttribute("y1", String(fromNode.y));
      line.setAttribute("x2", String(toNode.x));
      line.setAttribute("y2", String(toNode.y));
      line.setAttribute("class", `wire ${errorComponents.has(component.instanceId) ? "error" : ""}`);
      refs.wireLayer.appendChild(line);

      const chip = document.createElement("div");
      chip.className = `component-chip ${errorComponents.has(component.instanceId) ? "error" : ""}`;
      chip.style.left = `${(fromNode.x + toNode.x) / 2}px`;
      chip.style.top = `${(fromNode.y + toNode.y) / 2}px`;
      chip.innerHTML = `
        <strong>${component.name}</strong>
        <small>${component.fromNode} -> ${component.toNode}</small>
      `;

      if (component.componentId === "switch") {
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.textContent = component.state.closed ? "Closed" : "Open";
        toggle.addEventListener("click", () => {
          component.state.closed = !component.state.closed;
          state.analysis = null;
          state.validation = null;
          renderBoard();
        });
        chip.appendChild(toggle);
      }

      const removeButton = document.createElement("button");
      removeButton.type = "button";
      removeButton.textContent = "Remove";
      removeButton.addEventListener("click", () => removeComponent(component.instanceId));
      chip.appendChild(removeButton);

      refs.componentLayer.appendChild(chip);
    });
  }

  function removeComponent(instanceId) {
    const index = state.placedComponents.findIndex((item) => item.instanceId === instanceId);
    if (index < 0) {
      return;
    }

    const [removed] = state.placedComponents.splice(index, 1);
    state.inventoryRemaining[removed.componentId] = (state.inventoryRemaining[removed.componentId] ?? 0) + 1;
    state.analysis = null;
    state.validation = null;
    renderPalette();
    renderBoard();
    renderPlacedList();
  }

  function renderPlacedList() {
    refs.placedList.innerHTML = state.placedComponents.length
      ? state.placedComponents
          .map((component) => `<li>${component.name}: ${component.fromNode} -> ${component.toNode}</li>`)
          .join("")
      : "<li>No components placed yet.</li>";
  }

  function renderFallbackError(message) {
    refs.feedbackBadge.textContent = "ERROR";
    refs.feedbackBadge.className = "badge fail";
    refs.feedbackSummary.textContent = message;
    refs.feedbackPass.innerHTML = "";
    refs.feedbackFail.innerHTML = `<li>${message}</li>`;
    refs.analysisMetrics.innerHTML = "";
    refs.analysisBranches.innerHTML = "";
  }
})();
