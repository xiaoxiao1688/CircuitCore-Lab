(() => {
  const state = {
    title: "CircuitCore Workbench",
    description: "",
    notes: [],
    nodes: [],
    components: [],
    analysisModes: [],
    selectedAnalysisMode: "dc_operating_point",
    transientStopTime: 0.01,
    transientStepTime: 0.001,
    selectedComponentId: null,
    selectedProbeType: null,
    pendingNodeId: null,
    placements: [],
    probes: [],
    instanceSeed: 0,
    probeSeed: 0,
    diagnostics: null,
    waveform: null,
    waveformVisibility: {},
    waveformViewport: { start: 0, end: 1 },
    waveformHover: { active: false, timeIndex: null },
    waveformRenderContext: null,
  };

  const refs = {
    description: document.querySelector("#project-description"),
    paletteList: document.querySelector("#palette-list"),
    solverNotes: document.querySelector("#solver-notes"),
    placementHint: document.querySelector("#placement-hint"),
    analysisModeSelect: document.querySelector("#analysis-mode-select"),
    transientStopInput: document.querySelector("#transient-stop-input"),
    transientStepInput: document.querySelector("#transient-step-input"),
    addVoltageProbeButton: document.querySelector("#add-voltage-probe-button"),
    addCurrentProbeButton: document.querySelector("#add-current-probe-button"),
    probeHint: document.querySelector("#probe-hint"),
    probeList: document.querySelector("#probe-list"),
    wireLayer: document.querySelector("#wire-layer"),
    nodeLayer: document.querySelector("#node-layer"),
    componentLayer: document.querySelector("#component-layer"),
    placedList: document.querySelector("#placed-list"),
    analyzeButton: document.querySelector("#analyze-button"),
    resetButton: document.querySelector("#reset-button"),
    statusBadge: document.querySelector("#status-badge"),
    summaryText: document.querySelector("#summary-text"),
    findingList: document.querySelector("#finding-list"),
    metricList: document.querySelector("#metric-list"),
    projectSummaryList: document.querySelector("#project-summary-list"),
    nodeVoltageList: document.querySelector("#node-voltage-list"),
    branchList: document.querySelector("#branch-list"),
    probeResultList: document.querySelector("#probe-result-list"),
    transientSummary: document.querySelector("#transient-summary"),
    transientStepList: document.querySelector("#transient-step-list"),
    waveformPanLeftButton: document.querySelector("#waveform-pan-left-button"),
    waveformZoomInButton: document.querySelector("#waveform-zoom-in-button"),
    waveformZoomOutButton: document.querySelector("#waveform-zoom-out-button"),
    waveformPanRightButton: document.querySelector("#waveform-pan-right-button"),
    waveformResetButton: document.querySelector("#waveform-reset-button"),
    waveformMeta: document.querySelector("#waveform-meta"),
    waveformChart: document.querySelector("#waveform-chart"),
    waveformTraceList: document.querySelector("#waveform-trace-list"),
  };

  refs.analyzeButton.addEventListener("click", runAnalysis);
  refs.resetButton.addEventListener("click", resetWorkbench);
  refs.addVoltageProbeButton.addEventListener("click", () => {
    state.selectedProbeType = "node_voltage";
    state.selectedComponentId = null;
    state.pendingNodeId = null;
    refs.probeHint.textContent = "Voltage probe mode is active. Click one node to place a probe.";
    renderPalette();
    renderBoard();
  });
  refs.addCurrentProbeButton.addEventListener("click", () => {
    state.selectedProbeType = "branch_current";
    state.selectedComponentId = null;
    state.pendingNodeId = null;
    refs.probeHint.textContent = "Current probe mode is active. Click one component chip to place a probe.";
    renderPalette();
    renderBoard();
  });
  refs.analysisModeSelect.addEventListener("change", () => {
    state.selectedAnalysisMode = refs.analysisModeSelect.value;
    clearAnalysisState();
  });
  refs.waveformPanLeftButton.addEventListener("click", () => panWaveform(-1));
  refs.waveformPanRightButton.addEventListener("click", () => panWaveform(1));
  refs.waveformZoomInButton.addEventListener("click", () => zoomWaveform(0.55));
  refs.waveformZoomOutButton.addEventListener("click", () => zoomWaveform(1.8));
  refs.waveformResetButton.addEventListener("click", () => {
    resetWaveformViewport();
    renderWaveformPanel();
  });
  refs.transientStopInput.addEventListener("change", () => {
    state.transientStopTime = Number(refs.transientStopInput.value) || 0.01;
    clearAnalysisState();
  });
  refs.transientStepInput.addEventListener("change", () => {
    state.transientStepTime = Number(refs.transientStepInput.value) || 0.001;
    clearAnalysisState();
  });

  bootstrap().catch((error) => {
    renderFatal(`Bootstrap failed: ${error.message}`);
  });

  async function bootstrap() {
    const response = await fetch("/api/bootstrap");
    const payload = await response.json();
    if (!payload.ok) {
      throw new Error(payload.error || "Unknown bootstrap error.");
    }

    state.title = payload.title;
    state.description = payload.description || "";
    state.notes = payload.solverNotes || [];
    state.nodes = payload.nodes || [];
    state.components = payload.components || [];
    state.analysisModes = payload.analysisModes || [];
    state.selectedAnalysisMode = payload.defaults?.analysisMode || "dc_operating_point";
    state.transientStopTime = payload.defaults?.transientStopTime || 0.01;
    state.transientStepTime = payload.defaults?.transientStepTime || 0.001;

    document.title = state.title;
    refs.description.textContent = state.description;
    refs.solverNotes.innerHTML = state.notes.map((note) => `<li>${note}</li>`).join("");
    refs.analysisModeSelect.innerHTML = state.analysisModes
      .map((mode) => `<option value="${mode.id}">${mode.name}</option>`)
      .join("");
    refs.analysisModeSelect.value = state.selectedAnalysisMode;
    refs.transientStopInput.value = String(state.transientStopTime);
    refs.transientStepInput.value = String(state.transientStepTime);

    renderPalette();
    renderNodes();
    resetWorkbench();
  }

  function resetWorkbench() {
    state.selectedComponentId = null;
    state.selectedProbeType = null;
    state.pendingNodeId = null;
    state.placements = [];
    state.probes = [];
    state.instanceSeed = 0;
    state.probeSeed = 0;
    state.waveform = null;
    state.waveformVisibility = {};
    resetWaveformViewport();

    refs.placementHint.textContent = "Select a component, then click two nodes to place it.";
    refs.probeHint.textContent = "Probe mode is idle.";
    clearAnalysisState();
    renderPalette();
    renderBoard();
    renderPlacedList();
    renderProbeList();
  }

  function renderPalette() {
    refs.paletteList.innerHTML = "";
    state.components.forEach((component) => {
      const card = document.createElement("div");
      card.className = "palette-card";
      card.innerHTML = `
        <strong>${component.name}</strong>
        <p>${component.description}</p>
      `;

      const button = document.createElement("button");
      button.type = "button";
      button.className = state.selectedComponentId === component.id ? "selected" : "";
      button.textContent = state.selectedComponentId === component.id ? "Selected" : "Select";
      button.addEventListener("click", () => {
        state.selectedComponentId = component.id;
        state.selectedProbeType = null;
        state.pendingNodeId = null;
        refs.probeHint.textContent = "Probe mode is idle.";
        refs.placementHint.textContent = `${component.name} selected. Click a start node and an end node.`;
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
      button.dataset.nodeId = node.id;
      button.style.left = `${node.x}px`;
      button.style.top = `${node.y}px`;
      button.innerHTML = `<span>${node.label}</span>`;
      button.addEventListener("click", () => handleNodeClick(node.id));
      refs.nodeLayer.appendChild(button);
    });
  }

  function handleNodeClick(nodeId) {
    if (state.selectedProbeType === "node_voltage") {
      addNodeVoltageProbe(nodeId);
      return;
    }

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
      refs.placementHint.textContent = "Start and end nodes must be different.";
      return;
    }

    const definition = getComponent(state.selectedComponentId);
    if (!definition) {
      return;
    }

    state.instanceSeed += 1;
    state.placements.push({
      instanceId: `${definition.id}-${state.instanceSeed}`,
      componentId: definition.id,
      fromNode: state.pendingNodeId,
      toNode: nodeId,
      parameters: { ...definition.defaultParameters },
      state: definition.model === "switch" ? { closed: Boolean(definition.defaultParameters.closed) } : {},
    });

    state.pendingNodeId = null;
    clearAnalysisState();
    refs.placementHint.textContent = `${definition.name} placed. Continue building or run DC analysis.`;
    renderBoard();
    renderPlacedList();
  }

  async function runAnalysis() {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        placements: state.placements,
        probes: state.probes,
        analysis: {
          mode: state.selectedAnalysisMode,
          transientStopTime: state.transientStopTime,
          transientStepTime: state.transientStepTime,
        },
      }),
    });
    const payload = await response.json();
    if (!payload.ok) {
      renderFatal(payload.error || "Backend analysis failed.");
      return;
    }

    state.diagnostics = payload.diagnostics;
    renderResults(payload);
    renderBoard();
  }

  function renderResults(payload) {
    const diagnostics = payload.diagnostics || { status: "info", summary: "", findings: [] };
    const project = payload.project || {};
    const solution = payload.solution || { metrics: [], nodeVoltages: [], branchResults: [] };
    const probeSummary = payload.probes || { results: [] };
    const transient = payload.transient || { summary: "", nextSteps: [] };
    updateWaveformState(transient.waveform);

    refs.statusBadge.textContent = diagnostics.status.toUpperCase();
    refs.statusBadge.className = `badge ${badgeClass(diagnostics.status)}`;
    refs.summaryText.textContent = diagnostics.summary || "No summary.";

    refs.findingList.innerHTML = diagnostics.findings.length
      ? diagnostics.findings
          .map((item) => `<li><strong>${item.title}</strong><div>${item.message}</div></li>`)
          .join("")
      : "<li>No findings.</li>";

    refs.metricList.innerHTML = solution.metrics.length
      ? solution.metrics.map((metric) => `<div class="metric"><strong>${metric.value}</strong><div>${metric.label}</div></div>`).join("")
      : "";

    refs.projectSummaryList.innerHTML = [
      `placements: ${project.placementCount ?? 0}`,
      `probes: ${project.probeCount ?? 0}`,
      `nets: ${project.netCount ?? 0}`,
      `analysis mode: ${project.analysisMode ?? state.selectedAnalysisMode}`,
      `dynamic parts: ${project.dynamicComponentCount ?? 0}`,
      `switches closed/open: ${project.switchStateSummary?.closed ?? 0}/${project.switchStateSummary?.open ?? 0}`,
    ].map((item) => `<li>${item}</li>`).join("");

    refs.nodeVoltageList.innerHTML = solution.nodeVoltages.length
      ? solution.nodeVoltages
          .map((node) => `<li><strong>${node.netId}</strong> (${node.memberNodes.join(", ")}): ${formatValue(node.voltage, "V")}</li>`)
          .join("")
      : "<li>No node voltages available.</li>";

    refs.branchList.innerHTML = solution.branchResults.length
      ? solution.branchResults
          .map(
            (branch) =>
              `<li><strong>${branch.name}</strong> ${branch.nodeA} -> ${branch.nodeB}<div>Current: ${formatValue(branch.current, "A")} | Power: ${formatValue(branch.power, "W")} | Drop: ${formatValue(branch.voltageDrop, "V")}</div></li>`,
          )
          .join("")
      : "<li>No branch results available.</li>";

    refs.probeResultList.innerHTML = probeSummary.results?.length
      ? probeSummary.results
          .map(
            (probe) =>
              `<li><strong>${probe.label}</strong><div>${probe.probeType} | ${probe.targetId} | ${formatValue(probe.value, probe.unit || "")}</div></li>`,
          )
          .join("")
      : "<li>No probes configured.</li>";

    refs.transientSummary.textContent = transient.summary || "No transient framework response.";
    refs.transientStepList.innerHTML = transient.nextSteps?.length
      ? transient.nextSteps.map((step) => `<li>${step}</li>`).join("")
      : "<li>No transient steps available.</li>";
    renderWaveformPanel();
  }

  function renderBoard() {
    refs.wireLayer.innerHTML = "";
    refs.componentLayer.innerHTML = "";

    const highlightedComponents = new Set(state.diagnostics?.highlightedComponents || []);
    const highlightedNodes = new Set(state.diagnostics?.highlightedNodes || []);

    state.nodes.forEach((node) => {
      const nodeEl = refs.nodeLayer.querySelector(`[data-node-id="${node.id}"]`);
      if (!nodeEl) {
        return;
      }
      nodeEl.classList.toggle("selected", node.id === state.pendingNodeId);
      nodeEl.classList.toggle("error", highlightedNodes.has(node.id));
      nodeEl.classList.toggle("probe", state.probes.some((probe) => probe.targetKind === "node" && probe.targetId === node.id));
    });

    state.placements.forEach((placement) => {
      const fromNode = state.nodes.find((node) => node.id === placement.fromNode);
      const toNode = state.nodes.find((node) => node.id === placement.toNode);
      const definition = getComponent(placement.componentId);
      if (!fromNode || !toNode || !definition) {
        return;
      }

      const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
      line.setAttribute("x1", String(fromNode.x));
      line.setAttribute("y1", String(fromNode.y));
      line.setAttribute("x2", String(toNode.x));
      line.setAttribute("y2", String(toNode.y));
      line.setAttribute("class", `wire ${highlightedComponents.has(placement.instanceId) ? "error" : ""}`);
      refs.wireLayer.appendChild(line);

      const chip = document.createElement("div");
      chip.className = `component-chip ${highlightedComponents.has(placement.instanceId) ? "error" : ""}`;
      chip.classList.toggle("probe", state.probes.some((probe) => probe.targetKind === "component" && probe.targetId === placement.instanceId));
      chip.style.left = `${(fromNode.x + toNode.x) / 2}px`;
      chip.style.top = `${(fromNode.y + toNode.y) / 2}px`;
      chip.innerHTML = `
        <strong>${definition.name}</strong>
        <small>${placement.fromNode} -> ${placement.toNode}</small>
      `;

      if (placement.componentId === "switch") {
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.textContent = placement.state.closed ? "Closed" : "Open";
        toggle.addEventListener("click", () => {
          placement.state.closed = !placement.state.closed;
          clearAnalysisState();
          renderBoard();
        });
        chip.appendChild(toggle);
      }

      const removeButton = document.createElement("button");
      removeButton.type = "button";
      removeButton.textContent = "Remove";
      removeButton.addEventListener("click", () => removePlacement(placement.instanceId));
      chip.appendChild(removeButton);

      chip.addEventListener("click", (event) => {
        if (event.target.tagName === "BUTTON") {
          return;
        }
        if (state.selectedProbeType === "branch_current") {
          addBranchCurrentProbe(placement.instanceId, definition.name);
        }
      });

      refs.componentLayer.appendChild(chip);
    });
  }

  function removePlacement(instanceId) {
    const index = state.placements.findIndex((placement) => placement.instanceId === instanceId);
    if (index < 0) {
      return;
    }
    state.placements.splice(index, 1);
    clearAnalysisState();
    renderBoard();
    renderPlacedList();
  }

  function renderPlacedList() {
    refs.placedList.innerHTML = state.placements.length
      ? state.placements
          .map((placement) => `<li>${placement.instanceId}: ${placement.fromNode} -> ${placement.toNode}</li>`)
          .join("")
      : "<li>No components placed yet.</li>";
  }

  function renderProbeList() {
    refs.probeList.innerHTML = state.probes.length
      ? state.probes.map((probe) => `<li>${probe.label}: ${probe.targetId}</li>`).join("")
      : "<li>No probes placed yet.</li>";
  }

  function getComponent(componentId) {
    return state.components.find((component) => component.id === componentId);
  }

  function addNodeVoltageProbe(nodeId) {
    if (state.probes.some((probe) => probe.probeType === "node_voltage" && probe.targetId === nodeId)) {
      refs.probeHint.textContent = `A voltage probe already exists on ${nodeId}.`;
      return;
    }

    state.probeSeed += 1;
    state.probes.push({
      probeId: `probe-${state.probeSeed}`,
      probeType: "node_voltage",
      targetKind: "node",
      targetId: nodeId,
      label: `V(${nodeId})`,
    });
    state.selectedProbeType = null;
    refs.probeHint.textContent = `Voltage probe placed on ${nodeId}.`;
    clearAnalysisState();
    renderProbeList();
    renderBoard();
  }

  function addBranchCurrentProbe(instanceId, componentName) {
    if (state.probes.some((probe) => probe.probeType === "branch_current" && probe.targetId === instanceId)) {
      refs.probeHint.textContent = `A current probe already exists on ${instanceId}.`;
      return;
    }

    state.probeSeed += 1;
    state.probes.push({
      probeId: `probe-${state.probeSeed}`,
      probeType: "branch_current",
      targetKind: "component",
      targetId: instanceId,
      label: `I(${componentName} ${instanceId})`,
    });
    state.selectedProbeType = null;
    refs.probeHint.textContent = `Current probe placed on ${instanceId}.`;
    clearAnalysisState();
    renderProbeList();
    renderBoard();
  }

  function badgeClass(status) {
    if (status === "error") {
      return "fail";
    }
    if (status === "warning") {
      return "warn";
    }
    if (status === "success") {
      return "pass";
    }
    return "";
  }

  function formatValue(value, unit) {
    if (value === null || value === undefined) {
      return `n/a ${unit}`;
    }
    return `${value} ${unit}`;
  }

  function renderFatal(message) {
    state.waveform = null;
    state.waveformVisibility = {};
    refs.statusBadge.textContent = "ERROR";
    refs.statusBadge.className = "badge fail";
    refs.summaryText.textContent = message;
    refs.findingList.innerHTML = `<li>${message}</li>`;
    refs.metricList.innerHTML = "";
    refs.projectSummaryList.innerHTML = "";
    refs.nodeVoltageList.innerHTML = "";
    refs.branchList.innerHTML = "";
    refs.probeResultList.innerHTML = "";
    refs.transientSummary.textContent = message;
    refs.transientStepList.innerHTML = "";
    refs.waveformMeta.textContent = message;
    refs.waveformChart.innerHTML = "";
    refs.waveformTraceList.innerHTML = "";
  }

  function clearAnalysisState() {
    state.diagnostics = null;
    state.waveform = null;
    state.waveformVisibility = {};
    resetWaveformViewport();
    refs.statusBadge.textContent = "IDLE";
    refs.statusBadge.className = "badge";
    refs.summaryText.textContent = "Bench changed. Run analysis again.";
    refs.findingList.innerHTML = "<li>Waiting for a fresh backend solve.</li>";
    refs.metricList.innerHTML = "";
    refs.nodeVoltageList.innerHTML = "";
    refs.branchList.innerHTML = "";
    refs.probeResultList.innerHTML = state.probes.length ? "<li>Run analysis to update probe readout.</li>" : "<li>No probes configured.</li>";
    refs.transientSummary.textContent = "No transient request yet.";
    refs.transientStepList.innerHTML = "<li>Transient framework is waiting for an analysis request.</li>";
    refs.waveformMeta.textContent = "No waveform loaded.";
    refs.waveformChart.innerHTML = "";
    refs.waveformTraceList.innerHTML = "<li>No waveform traces available.</li>";
  }

  function renderWaveformPanel() {
    renderWaveformLegend();
    renderWaveformChart(state.waveform);
  }

  function renderWaveformLegend() {
    const traces = state.waveform?.traces || [];
    if (!traces.length) {
      refs.waveformMeta.textContent = "No waveform loaded.";
      refs.waveformTraceList.innerHTML = "<li>No waveform traces available.</li>";
      return;
    }

    const visibleTraces = getVisibleWaveformTraces();
    const units = [...new Set(visibleTraces.map((trace) => trace.unit).filter(Boolean))];
    const viewport = state.waveformViewport;
    refs.waveformMeta.textContent = `Visible traces: ${visibleTraces.length}/${traces.length} | Units: ${units.join(", ") || "n/a"} | Window: ${formatNumber(viewport.start * 100)}% - ${formatNumber(viewport.end * 100)}%`;
    refs.waveformTraceList.innerHTML = traces
      .map((trace) => {
        const visible = state.waveformVisibility[trace.probeId] !== false;
        return `<li class="${visible ? "legend-on" : "legend-off"}"><button type="button" data-probe-id="${trace.probeId}" class="legend-toggle">${visible ? "Hide" : "Show"}</button><strong>${trace.label}</strong><div>${trace.unit} | samples: ${trace.sampleCount} | first: ${formatValue(trace.firstValue, trace.unit)} | last: ${formatValue(trace.lastValue, trace.unit)}</div></li>`;
      })
      .join("");

    refs.waveformTraceList.querySelectorAll("[data-probe-id]").forEach((button) => {
      button.addEventListener("click", () => {
        toggleWaveformTrace(button.dataset.probeId);
      });
    });
  }

  function renderWaveformChart(waveform) {
    refs.waveformChart.innerHTML = "";
    const traces = getVisibleWaveformTraces();
    if (!traces.length) {
      state.waveformRenderContext = null;
      state.waveformHover = { active: false, timeIndex: null };
      hideWaveformTooltip();
      return;
    }

    const width = 320;
    const padX = 28;
    const padY = 18;
    const palette = ["#175b96", "#b03a28", "#1b6d31", "#875600"];
    const baseTime = waveform?.time || [];
    const view = resolveWaveformViewport(baseTime);
    const time = baseTime.slice(view.startIndex, view.endIndex + 1);
    const slicedTraces = traces.map((trace) => ({
      ...trace,
      values: (trace.values || []).slice(view.startIndex, view.endIndex + 1),
    }));
    
    // 按单位分组
    const tracesByUnit = {};
    slicedTraces.forEach(trace => {
      const unit = trace.unit || "unknown";
      if (!tracesByUnit[unit]) {
        tracesByUnit[unit] = [];
      }
      tracesByUnit[unit].push(trace);
    });
    
    const units = Object.keys(tracesByUnit);
    const subplotHeight = 180 / units.length;
    
    const minX = time.length ? time[0] : 0;
    const maxX = time.length ? time[time.length - 1] : 1;
    const xSpan = Math.max(maxX - minX, 1e-9);
    
    // 准备渲染上下文
    const subplotContexts = [];
    let currentY = 0;
    
    // 为每个单位创建子图
    units.forEach((unit, unitIndex) => {
      const unitTraces = tracesByUnit[unit];
      const points = unitTraces.flatMap((trace) => trace.values || []);
      
      if (!points.length) {
        currentY += subplotHeight;
        return;
      }
      
      let minY = Math.min(...points);
      let maxY = Math.max(...points);
      if (minY === maxY) {
        minY -= 1;
        maxY += 1;
      }
      
      const ySpan = Math.max(maxY - minY, 1e-9);
      const subplotY = currentY;
      
      // 绘制子图网格
      appendWaveformGrid(width, subplotHeight, padX, padY, minX, maxX, minY, maxY, subplotY);
      
      // 绘制波形
      unitTraces.forEach((trace, traceIndex) => {
        const values = trace.values || [];
        if (!values.length) {
          return;
        }
        
        const d = values
          .map((value, pointIndex) => {
            const x = padX + (((time[pointIndex] ?? minX) - minX) / xSpan) * (width - padX * 2);
            const y = subplotY + subplotHeight - padY - ((value - minY) / ySpan) * (subplotHeight - padY * 2);
            return `${pointIndex === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
          })
          .join(" ");

        const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
        path.setAttribute("d", d);
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", palette[(unitIndex * 4 + traceIndex) % palette.length]);
        path.setAttribute("stroke-width", "2");
        refs.waveformChart.appendChild(path);
      });
      
      // 添加单位标签
      const labelTop = svgText(padX, subplotY + 12, `${formatNumber(minY)} / ${formatNumber(maxY)} ${unit}`);
      refs.waveformChart.appendChild(labelTop);
      
      // 保存子图上下文
      subplotContexts.push({
        unit,
        y: subplotY,
        height: subplotHeight,
        minY,
        maxY,
        ySpan,
        traces: unitTraces
      });
      
      currentY += subplotHeight;
    });
    
    // 添加时间标签
    const labelBottom = svgText(width - padX - 42, 180 - 4, `${formatNumber(minX)}s - ${formatNumber(maxX)}s`);
    refs.waveformChart.appendChild(labelBottom);
    
    // 创建悬停组
    const hoverGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
    hoverGroup.setAttribute("id", "waveform-hover-group");
    hoverGroup.style.display = "none";

    // 垂直线
    const crosshairV = svgLine(0, 0, 0, 180, "crosshair-v");
    crosshairV.setAttribute("id", "crosshair-v");
    hoverGroup.appendChild(crosshairV);

    // 为每个 trace 创建点
    slicedTraces.forEach((trace, index) => {
      const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      dot.setAttribute("id", `trace-dot-${trace.probeId}`);
      dot.setAttribute("r", "4");
      dot.setAttribute("fill", palette[index % palette.length]);
      dot.setAttribute("stroke", "#ffffff");
      dot.setAttribute("stroke-width", "1.5");
      hoverGroup.appendChild(dot);
    });

    refs.waveformChart.appendChild(hoverGroup);

    // 点击区域
    const hitArea = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    hitArea.setAttribute("x", String(padX));
    hitArea.setAttribute("y", "0");
    hitArea.setAttribute("width", String(width - padX * 2));
    hitArea.setAttribute("height", "180");
    hitArea.setAttribute("fill", "transparent");
    hitArea.style.cursor = "crosshair";
    hitArea.addEventListener("mousemove", handleWaveformMouseMove);
    hitArea.addEventListener("mouseleave", handleWaveformMouseLeave);
    refs.waveformChart.appendChild(hitArea);

    // 更新渲染上下文
    state.waveformRenderContext = {
      width,
      height: 180,
      padX,
      padY,
      minX,
      maxX,
      xSpan,
      time,
      slicedTraces,
      palette,
      view,
      subplotContexts,
      units
    };

    if (state.waveformHover.active && state.waveformHover.timeIndex !== null) {
      updateWaveformHoverDisplay();
    }
  }

  function appendWaveformGrid(width, height, padX, padY, minX, maxX, minY, maxY, yOffset = 0) {
    const xTicks = 4;
    const yTicks = 4;
    const innerWidth = width - padX * 2;
    const innerHeight = height - padY * 2;

    for (let index = 0; index <= xTicks; index += 1) {
      const x = padX + (innerWidth * index) / xTicks;
      refs.waveformChart.appendChild(svgLine(x, yOffset + padY, x, yOffset + height - padY, index === 0 ? "axis" : "grid"));
    }

    for (let index = 0; index <= yTicks; index += 1) {
      const y = yOffset + height - padY - (innerHeight * index) / yTicks;
      refs.waveformChart.appendChild(svgLine(padX, y, width - padX, y, index === 0 ? "axis" : "grid"));
      const value = minY + ((maxY - minY) * index) / yTicks;
      refs.waveformChart.appendChild(svgText(2, y + 4, formatNumber(value)));
    }
  }

  function svgLine(x1, y1, x2, y2, className) {
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", String(x1));
    line.setAttribute("y1", String(y1));
    line.setAttribute("x2", String(x2));
    line.setAttribute("y2", String(y2));
    line.setAttribute("class", className);
    return line;
  }

  function svgText(x, y, text) {
    const label = document.createElementNS("http://www.w3.org/2000/svg", "text");
    label.setAttribute("x", String(x));
    label.setAttribute("y", String(y));
    label.setAttribute("class", "axis-label");
    label.textContent = text;
    return label;
  }

  function formatNumber(value) {
    return Number(value).toFixed(3).replace(/\.?0+$/, "");
  }

  function handleWaveformMouseMove(event) {
    const ctx = state.waveformRenderContext;
    if (!ctx) {
      return;
    }

    const svgRect = refs.waveformChart.getBoundingClientRect();
    const scaleX = ctx.width / svgRect.width;
    const scaleY = ctx.height / svgRect.height;

    const clientX = event.clientX - svgRect.left;
    const clientY = event.clientY - svgRect.top;
    const svgX = clientX * scaleX;
    const svgY = clientY * scaleY;

    const clampedX = Math.max(ctx.padX, Math.min(ctx.width - ctx.padX, svgX));
    const normalizedX = (clampedX - ctx.padX) / (ctx.width - ctx.padX * 2);
    const targetTime = ctx.minX + normalizedX * ctx.xSpan;

    let nearestIndex = 0;
    let nearestDist = Infinity;
    for (let i = 0; i < ctx.time.length; i += 1) {
      const dist = Math.abs(ctx.time[i] - targetTime);
      if (dist < nearestDist) {
        nearestDist = dist;
        nearestIndex = i;
      }
    }

    state.waveformHover = {
      active: true,
      timeIndex: nearestIndex,
      screenX: event.clientX,
      screenY: event.clientY,
      svgX: clampedX,
      svgY: svgY,
    };

    updateWaveformHoverDisplay();
  }

  function handleWaveformMouseLeave() {
    clearWaveformHover();
  }

  function updateWaveformHoverDisplay() {
    const ctx = state.waveformRenderContext;
    if (!ctx || !state.waveformHover.active || state.waveformHover.timeIndex === null) {
      return;
    }

    const hoverGroup = document.getElementById("waveform-hover-group");
    if (!hoverGroup) {
      return;
    }

    const timeIndex = state.waveformHover.timeIndex;
    if (timeIndex < 0 || timeIndex >= ctx.time.length) {
      clearWaveformHover();
      return;
    }

    const currentTime = ctx.time[timeIndex];
    if (currentTime === undefined || currentTime === null) {
      clearWaveformHover();
      return;
    }

    const x = ctx.padX + ((currentTime - ctx.minX) / ctx.xSpan) * (ctx.width - ctx.padX * 2);

    hoverGroup.style.display = "block";

    const crosshairV = document.getElementById("crosshair-v");
    if (crosshairV) {
      crosshairV.setAttribute("x1", x.toFixed(2));
      crosshairV.setAttribute("x2", x.toFixed(2));
    }

    const visibleTraces = getVisibleWaveformTraces();
    const tooltipData = [];

    ctx.slicedTraces.forEach((trace, index) => {
      const isVisible = visibleTraces.some((t) => t.probeId === trace.probeId);
      const dot = document.getElementById(`trace-dot-${trace.probeId}`);

      if (!isVisible || !dot) {
        if (dot) {
          dot.style.display = "none";
        }
        return;
      }

      const value = trace.values[timeIndex];
      if (value === undefined || value === null) {
        dot.style.display = "none";
        return;
      }

      // 找到对应的子图上下文
      const subplotCtx = ctx.subplotContexts.find(subplot => 
        subplot.traces.some(t => t.probeId === trace.probeId)
      );
      
      if (!subplotCtx) {
        dot.style.display = "none";
        return;
      }

      dot.style.display = "block";
      const y = subplotCtx.y + subplotCtx.height - ctx.padY - ((value - subplotCtx.minY) / subplotCtx.ySpan) * (subplotCtx.height - ctx.padY * 2);
      dot.setAttribute("cx", x.toFixed(2));
      dot.setAttribute("cy", y.toFixed(2));

      tooltipData.push({
        label: trace.label,
        value: value,
        unit: trace.unit,
        color: ctx.palette[index % ctx.palette.length],
      });
    });

    showWaveformTooltip(currentTime, tooltipData);
  }

  function showWaveformTooltip(time, data) {
    let tooltip = document.getElementById("waveform-tooltip");
    if (!tooltip) {
      tooltip = document.createElement("div");
      tooltip.setAttribute("id", "waveform-tooltip");
      tooltip.className = "waveform-tooltip";
      document.body.appendChild(tooltip);
    }

    const timeStr = `t = ${formatNumber(time)}s`;
    const dataHtml = data
      .map(
        (item) =>
          `<div class="tooltip-row"><span class="tooltip-color" style="background:${item.color}"></span><span class="tooltip-label">${item.label}:</span><span class="tooltip-value">${formatNumber(item.value)} ${item.unit}</span></div>`,
      )
      .join("");

    tooltip.innerHTML = `<div class="tooltip-time">${timeStr}</div>${dataHtml}`;
    tooltip.style.display = "block";

    const hover = state.waveformHover;
    if (hover && hover.screenX !== undefined) {
      const tooltipRect = tooltip.getBoundingClientRect();
      let left = hover.screenX + 16;
      let top = hover.screenY - 10;

      if (left + tooltipRect.width > window.innerWidth - 10) {
        left = hover.screenX - tooltipRect.width - 16;
      }
      if (top + tooltipRect.height > window.innerHeight - 10) {
        top = window.innerHeight - tooltipRect.height - 10;
      }
      if (top < 10) {
        top = 10;
      }

      tooltip.style.left = `${left}px`;
      tooltip.style.top = `${top}px`;
    }
  }

  function hideWaveformTooltip() {
    const tooltip = document.getElementById("waveform-tooltip");
    if (tooltip) {
      tooltip.style.display = "none";
    }
  }

  function clearWaveformHover() {
    state.waveformHover = { active: false, timeIndex: null };
    hideWaveformTooltip();

    const hoverGroup = document.getElementById("waveform-hover-group");
    if (hoverGroup) {
      hoverGroup.style.display = "none";
    }
  }

  function updateWaveformState(waveform) {
    state.waveform = waveform || null;
    const nextVisibility = {};
    (state.waveform?.traces || []).forEach((trace) => {
      nextVisibility[trace.probeId] = state.waveformVisibility[trace.probeId] !== false;
    });
    state.waveformVisibility = nextVisibility;
    resetWaveformViewport();
  }

  function toggleWaveformTrace(probeId) {
    state.waveformVisibility[probeId] = state.waveformVisibility[probeId] === false;
    renderWaveformPanel();
  }

  function getVisibleWaveformTraces() {
    const traces = state.waveform?.traces || [];
    return traces.filter((trace) => state.waveformVisibility[trace.probeId] !== false);
  }

  function resetWaveformViewport() {
    state.waveformViewport = { start: 0, end: 1 };
  }

  function zoomWaveform(factor) {
    if (!state.waveform?.time?.length) {
      return;
    }
    const start = state.waveformViewport.start;
    const end = state.waveformViewport.end;
    const center = (start + end) / 2;
    const span = Math.min(1, Math.max(0.05, (end - start) * factor));
    state.waveformViewport = clampViewport(center - span / 2, center + span / 2);
    renderWaveformPanel();
  }

  function panWaveform(direction) {
    if (!state.waveform?.time?.length) {
      return;
    }
    const start = state.waveformViewport.start;
    const end = state.waveformViewport.end;
    const span = end - start;
    const shift = span * 0.25 * direction;
    state.waveformViewport = clampViewport(start + shift, end + shift);
    renderWaveformPanel();
  }

  function clampViewport(start, end) {
    const span = Math.max(0.05, Math.min(1, end - start));
    let nextStart = Math.max(0, start);
    let nextEnd = nextStart + span;
    if (nextEnd > 1) {
      nextEnd = 1;
      nextStart = Math.max(0, 1 - span);
    }
    return { start: nextStart, end: nextEnd };
  }

  function resolveWaveformViewport(time) {
    if (!time.length) {
      return { startIndex: 0, endIndex: 0 };
    }
    const lastIndex = time.length - 1;
    const startIndex = Math.max(0, Math.min(lastIndex, Math.floor(state.waveformViewport.start * lastIndex)));
    const endIndex = Math.max(startIndex + 1, Math.min(lastIndex, Math.ceil(state.waveformViewport.end * lastIndex)));
    return { startIndex, endIndex };
  }
})();
