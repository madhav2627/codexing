/* Shared visual charts, question widgets, and AI tutor helpers for Codexing Aptitude Arena */

window.AptitudeUI = (function () {
  const esc = (v) => (window.CC ? CC.escapeHtml(v) : String(v ?? ""));

  const PALETTE = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"];

  function diffBadge(diff) {
    const d = String(diff || "easy").toLowerCase();
    const cls = d === "hard" ? "cc-badge-hard" : d === "medium" ? "cc-badge-medium" : "cc-badge-easy";
    return `<span class="${cls} capitalize">${esc(d)}</span>`;
  }

  function priorityBadge(priority) {
    const p = String(priority || "Core");
    const cls =
      p === "Core"
        ? "cc-badge-accent"
        : p === "Advanced"
        ? "cc-badge-hard"
        : "cc-badge-neutral";
    return `<span class="${cls}">${esc(p)}</span>`;
  }

  function statusPill(status) {
    if (status === "completed") {
      return '<span class="cc-badge bg-emerald-500/15 text-emerald-500 border-emerald-500/30">Completed</span>';
    }
    if (status === "in_progress") {
      return '<span class="cc-badge bg-amber-500/15 text-amber-500 border-amber-500/30">In Progress</span>';
    }
    return '<span class="cc-badge-neutral">Not Started</span>';
  }

  function renderTable(spec) {
    const cols = spec.columns || [];
    const rows = spec.rows || [];
    return `
      <div class="rounded-lg border border-line bg-elevated overflow-hidden my-3">
        ${spec.title ? `<div class="px-4 py-2.5 border-b border-line text-xs font-semibold uppercase tracking-wider text-ink-muted">${esc(spec.title)}</div>` : ""}
        <div class="overflow-x-auto">
          <table class="w-full text-sm border-collapse">
            <thead>
              <tr class="border-b border-line bg-subtle">
                ${cols.map((c) => `<th class="text-left px-3.5 py-2 text-xs font-semibold text-ink-muted whitespace-nowrap">${esc(c)}</th>`).join("")}
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r) => `
                  <tr class="border-b border-line last:border-0 hover:bg-subtle transition-colors">
                    ${r
                      .map(
                        (cell, idx) =>
                          `<td class="px-3.5 py-2 ${idx === 0 ? "font-medium text-ink" : "text-ink-muted tabular-nums"}">${esc(cell)}</td>`
                      )
                      .join("")}
                  </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderCaselet(spec) {
    return `
      <div class="rounded-lg border border-accent/30 bg-accent-subtle p-4 my-3">
        ${spec.title ? `<div class="text-xs font-semibold uppercase tracking-wider text-accent mb-1.5">${esc(spec.title)}</div>` : ""}
        <p class="text-sm text-ink leading-relaxed">${esc(spec.summary || "")}</p>
      </div>
    `;
  }

  function renderBarChart(spec) {
    const labels = spec.labels || [];
    const series = spec.series || [];
    const allVals = series.flatMap((s) => s.values || []);
    const maxVal = Math.max(10, ...allVals);
    const niceMax = Math.ceil((maxVal * 1.15) / 10) * 10;

    const width = 560;
    const height = 230;
    const padL = 42;
    const padR = 16;
    const padT = 22;
    const padB = 34;
    const chartW = width - padL - padR;
    const chartH = height - padT - padB;
    const groupW = chartW / Math.max(1, labels.length);
    const barW = Math.min(26, Math.max(10, (groupW - 18) / Math.max(1, series.length)));

    let svgBody = "";
    for (let t = 0; t <= 4; t++) {
      const y = padT + (chartH * t) / 4;
      const val = Math.round(niceMax * (1 - t / 4));
      svgBody += `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="currentColor" stroke-opacity="0.12" stroke-dasharray="3 3" />`;
      svgBody += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="currentColor" opacity="0.55" font-size="10">${val}</text>`;
    }

    labels.forEach((lbl, li) => {
      const gx = padL + li * groupW + groupW / 2;
      const totalBarsW = series.length * barW + (series.length - 1) * 4;
      const startX = gx - totalBarsW / 2;
      series.forEach((s, si) => {
        const v = Number((s.values || [])[li] || 0);
        const h = (v / niceMax) * chartH;
        const x = startX + si * (barW + 4);
        const y = padT + chartH - h;
        const color = PALETTE[si % PALETTE.length];
        svgBody += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${h.toFixed(1)}" rx="3" fill="${color}" opacity="0.92"></rect>`;
        svgBody += `<text x="${(x + barW / 2).toFixed(1)}" y="${(y - 4).toFixed(1)}" text-anchor="middle" fill="currentColor" opacity="0.8" font-size="9.5">${v}</text>`;
      });
      svgBody += `<text x="${gx.toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="currentColor" opacity="0.75" font-size="11">${esc(lbl)}</text>`;
    });

    const legend = series
      .map(
        (s, si) =>
          `<span class="inline-flex items-center gap-1.5 text-xs text-ink-muted"><span class="w-2.5 h-2.5 rounded-sm" style="background:${PALETTE[si % PALETTE.length]}"></span>${esc(s.name)}</span>`
      )
      .join("");

    return `
      <div class="rounded-lg border border-line bg-elevated p-4 my-3">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-ink-muted">${esc(spec.title || "Bar Chart")}</span>
          <div class="flex items-center gap-3">${legend}</div>
        </div>
        <svg viewBox="0 0 ${width} ${height}" class="w-full max-w-[580px] text-ink">${svgBody}</svg>
      </div>
    `;
  }

  function renderLineChart(spec) {
    const labels = spec.labels || [];
    const series = spec.series || [];
    const allVals = series.flatMap((s) => s.values || []);
    const maxVal = Math.max(10, ...allVals);
    const niceMax = Math.ceil((maxVal * 1.15) / 10) * 10;

    const width = 560;
    const height = 230;
    const padL = 42;
    const padR = 20;
    const padT = 22;
    const padB = 34;
    const chartW = width - padL - padR;
    const chartH = height - padT - padB;

    let svgBody = "";
    for (let t = 0; t <= 4; t++) {
      const y = padT + (chartH * t) / 4;
      const val = Math.round(niceMax * (1 - t / 4));
      svgBody += `<line x1="${padL}" y1="${y}" x2="${width - padR}" y2="${y}" stroke="currentColor" stroke-opacity="0.12" stroke-dasharray="3 3" />`;
      svgBody += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" fill="currentColor" opacity="0.55" font-size="10">${val}</text>`;
    }

    const xFor = (i) =>
      labels.length <= 1 ? padL + chartW / 2 : padL + (chartW * i) / (labels.length - 1);

    labels.forEach((lbl, i) => {
      svgBody += `<text x="${xFor(i).toFixed(1)}" y="${height - 10}" text-anchor="middle" fill="currentColor" opacity="0.75" font-size="11">${esc(lbl)}</text>`;
    });

    series.forEach((s, si) => {
      const color = PALETTE[si % PALETTE.length];
      const pts = (s.values || []).map((v, i) => {
        const x = xFor(i);
        const y = padT + chartH - (Number(v || 0) / niceMax) * chartH;
        return { x, y, v };
      });
      if (pts.length > 1) {
        const d = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");
        svgBody += `<path d="${d}" fill="none" stroke="${color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />`;
      }
      pts.forEach((p, idx) => {
        const dy = si % 2 === 0 ? -8 : 14;
        svgBody += `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4" fill="${color}" stroke="#0b0f17" stroke-width="1.5" />`;
        svgBody += `<text x="${p.x.toFixed(1)}" y="${(p.y + dy).toFixed(1)}" text-anchor="middle" fill="${color}" font-size="10" font-weight="600">${p.v}${idx === pts.length ? "" : ""}</text>`;
      });
    });

    const legend = series
      .map(
        (s, si) =>
          `<span class="inline-flex items-center gap-1.5 text-xs text-ink-muted"><span class="w-2.5 h-2.5 rounded-full" style="background:${PALETTE[si % PALETTE.length]}"></span>${esc(s.name)}</span>`
      )
      .join("");

    return `
      <div class="rounded-lg border border-line bg-elevated p-4 my-3">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-ink-muted">${esc(spec.title || "Line Chart")}</span>
          <div class="flex items-center gap-3">${legend}</div>
        </div>
        <svg viewBox="0 0 ${width} ${height}" class="w-full max-w-[580px] text-ink">${svgBody}</svg>
      </div>
    `;
  }

  function renderPieChart(spec) {
    const segs = spec.segments || [];
    const total = segs.reduce((acc, s) => acc + Number(s.percent || s.value || 0), 0) || 100;
    const cx = 100;
    const cy = 100;
    const r = 78;
    let angle = -Math.PI / 2;
    let paths = "";

    segs.forEach((s, i) => {
      const val = Number(s.percent || s.value || 0);
      const frac = val / total;
      const nextAngle = angle + frac * 2 * Math.PI;
      const x1 = cx + r * Math.cos(angle);
      const y1 = cy + r * Math.sin(angle);
      const x2 = cx + r * Math.cos(nextAngle);
      const y2 = cy + r * Math.sin(nextAngle);
      const largeArc = frac > 0.5 ? 1 : 0;
      const color = PALETTE[i % PALETTE.length];
      paths += `<path d="M ${cx} ${cy} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z" fill="${color}" stroke="#0f172a" stroke-width="1.5" />`;
      angle = nextAngle;
    });

    const legend = segs
      .map(
        (s, i) => `
        <div class="flex items-center justify-between gap-4 text-xs py-1">
          <span class="inline-flex items-center gap-2 text-ink">
            <span class="w-2.5 h-2.5 rounded-sm shrink-0" style="background:${PALETTE[i % PALETTE.length]}"></span>
            ${esc(s.label)}
          </span>
          <span class="font-semibold text-ink-muted tabular-nums">${esc(s.percent ?? s.value)}%</span>
        </div>`
      )
      .join("");

    return `
      <div class="rounded-lg border border-line bg-elevated p-4 my-3">
        <div class="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-3">${esc(spec.title || "Pie Chart")}</div>
        <div class="flex flex-wrap items-center gap-6">
          <svg viewBox="0 0 200 200" class="w-40 h-40 shrink-0">${paths}<circle cx="${cx}" cy="${cy}" r="34" fill="#0f172a" opacity="0.45" /></svg>
          <div class="flex-1 min-w-[180px] divide-y divide-edge/50">${legend}</div>
        </div>
      </div>
    `;
  }

  function renderVenn(spec) {
    const sets = spec.sets || [];
    const s1 = sets[0] || { label: "Set A", only: 0, color: "#3b82f6" };
    const s2 = sets[1] || { label: "Set B", only: 0, color: "#10b981" };
    return `
      <div class="rounded-lg border border-line bg-elevated p-4 my-3">
        <div class="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-1">${esc(spec.title || "Venn Diagram")}</div>
        ${spec.note ? `<div class="text-xs text-ink-muted mb-2">${esc(spec.note)}</div>` : ""}
        <svg viewBox="0 0 380 175" class="w-full max-w-[400px] text-ink">
          <rect x="4" y="4" width="372" height="167" rx="10" fill="none" stroke="currentColor" stroke-opacity="0.2" />
          <circle cx="145" cy="90" r="62" fill="${s1.color || "#3b82f6"}" fill-opacity="0.24" stroke="${s1.color || "#3b82f6"}" stroke-width="2" />
          <circle cx="235" cy="90" r="62" fill="${s2.color || "#10b981"}" fill-opacity="0.24" stroke="${s2.color || "#10b981"}" stroke-width="2" />
          <text x="112" y="40" text-anchor="middle" fill="${s1.color || "#3b82f6"}" font-size="12" font-weight="700">${esc(s1.label)}</text>
          <text x="268" y="40" text-anchor="middle" fill="${s2.color || "#10b981"}" font-size="12" font-weight="700">${esc(s2.label)}</text>
          <text x="115" y="95" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(s1.only)}</text>
          <text x="190" y="95" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(spec.both ?? 0)}</text>
          <text x="265" y="95" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(s2.only)}</text>
          <text x="355" y="156" text-anchor="end" fill="currentColor" opacity="0.7" font-size="11">Neither: ${esc(spec.neither ?? 0)}</text>
        </svg>
      </div>
    `;
  }

  function renderDice(spec) {
    const cubes = spec.cubes || [];
    const svgs = cubes
      .map(
        (c) => `
      <div class="flex flex-col items-center gap-1.5">
        <svg viewBox="0 0 130 130" class="w-28 h-28 text-ink">
          <polygon points="65,16 112,38 65,60 18,38" fill="#3b82f6" fill-opacity="0.2" stroke="currentColor" stroke-width="1.6" />
          <polygon points="18,38 65,60 65,112 18,90" fill="#3b82f6" fill-opacity="0.08" stroke="currentColor" stroke-width="1.6" />
          <polygon points="65,60 112,38 112,90 65,112" fill="#3b82f6" fill-opacity="0.14" stroke="currentColor" stroke-width="1.6" />
          <text x="65" y="42" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(c.top)}</text>
          <text x="41" y="81" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(c.front)}</text>
          <text x="89" y="81" text-anchor="middle" fill="currentColor" font-size="16" font-weight="700">${esc(c.right)}</text>
        </svg>
        <span class="text-xs font-medium text-ink-muted">${esc(c.label)}</span>
      </div>`
      )
      .join("");
    return `
      <div class="rounded-lg border border-line bg-elevated p-4 my-3">
        <div class="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-3">${esc(spec.title || "Dice Positions")}</div>
        <div class="flex flex-wrap items-center gap-8">${svgs}</div>
      </div>
    `;
  }

  function renderVisual(spec) {
    if (!spec || typeof spec !== "object") return "";
    switch (spec.type) {
      case "table":
        return renderTable(spec);
      case "caselet":
        return renderCaselet(spec);
      case "bar":
        return renderBarChart(spec);
      case "line":
        return renderLineChart(spec);
      case "pie":
        return renderPieChart(spec);
      case "venn":
        return renderVenn(spec);
      case "dice":
        return renderDice(spec);
      default:
        return "";
    }
  }

  function renderSolutionBox(q) {
    return `
      <div class="mt-4 rounded-lg border border-line bg-elevated p-4 space-y-2.5 cc-animate-in">
        <div class="flex items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-accent">Verified Solution</span>
          ${
            q.question_type === "numerical"
              ? `<span class="text-xs font-semibold text-emerald-500">Answer: ${esc(q.numerical_answer)}</span>`
              : `<span class="text-xs font-semibold text-emerald-500">Answer: Option ${String.fromCharCode(65 + Number(q.correct_option_index || 0))}</span>`
          }
        </div>
        <p class="text-sm text-ink leading-relaxed">${esc(q.explanation || "")}</p>
        ${q.approach ? `<div class="text-xs text-ink-muted"><strong class="text-ink">Approach:</strong> ${esc(q.approach)}</div>` : ""}
        ${q.shortcut ? `<div class="text-xs text-accent"><strong class="text-ink">Shortcut:</strong> ${esc(q.shortcut)}</div>` : ""}
        ${q.wrong_options_note ? `<div class="text-xs text-ink-muted"><strong class="text-ink">Distractor Traps:</strong> ${esc(q.wrong_options_note)}</div>` : ""}
      </div>
    `;
  }

  function formatDuration(secs) {
    const s = Math.max(0, Math.floor(Number(secs || 0)));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  }

  async function askAI(payload, opts) {
    const o = opts || {};
    return CC.api("/api/aptitude/ai/ask", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: o.timeoutMs || 145000,
    });
  }

  async function streamAI(payload, handlers) {
    const h = handlers || {};
    const timeoutMs = Number(h.timeoutMs || 145000);
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timer = controller && timeoutMs > 0 ? setTimeout(() => controller.abort(), timeoutMs) : null;
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrf = (csrfMeta && csrfMeta.getAttribute("content")) || "";

    let resp;
    try {
      resp = await fetch("/api/aptitude/ai/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
        },
        body: JSON.stringify(payload),
        credentials: "same-origin",
        signal: controller ? controller.signal : undefined,
      });
    } catch (err) {
      if (timer) clearTimeout(timer);
      if (err && err.name === "AbortError") {
        throw new Error(`AI response timed out after ${Math.round(timeoutMs / 1000)}s.`);
      }
      throw err;
    }

    const ct = resp.headers.get("content-type") || "";
    if (!resp.ok || ct.indexOf("text/event-stream") === -1) {
      if (timer) clearTimeout(timer);
      let data = null;
      try { data = await resp.json(); } catch (_) {}
      throw new Error((data && data.error) || `AI request failed (${resp.status})`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let fullText = "";

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";
        for (const frame of frames) {
          let evName = "message";
          let evData = "";
          for (const line of frame.split("\n")) {
            if (line.startsWith("event:")) evName = line.slice(6).trim();
            else if (line.startsWith("data:")) evData += line.slice(5).trim();
          }
          if (!evData) continue;
          let parsed = {};
          try { parsed = JSON.parse(evData); } catch (_) {}
          if (evName === "meta" && h.onMeta) h.onMeta(parsed);
          else if (evName === "chunk" && parsed.text) {
            fullText += parsed.text;
            if (h.onChunk) h.onChunk(parsed.text, fullText);
          } else if (evName === "error") {
            throw new Error(parsed.error || "Streaming AI request failed.");
          } else if (evName === "done") {
            if (parsed.text && !fullText) fullText = parsed.text;
            if (h.onDone) h.onDone(parsed, fullText);
          }
        }
      }
    } finally {
      if (timer) clearTimeout(timer);
    }
    return fullText;
  }

  return {
    diffBadge,
    priorityBadge,
    statusPill,
    renderVisual,
    renderSolutionBox,
    formatDuration,
    askAI,
    streamAI,
  };
})();
