/* Shared utilities for Admin Aptitude Management (upload progress, badges, taxonomy loaders, preview modal) */

window.AptAdmin = (function () {
  const esc = (v) => (window.CC ? CC.escapeHtml(v) : String(v ?? ""));

  function statusBadge(status) {
    const s = String(status || "draft").toLowerCase();
    if (s === "published") return '<span class="cc-badge bg-emerald-500/15 text-emerald-500 border-emerald-500/30">Published</span>';
    if (s === "archived") return '<span class="cc-badge-neutral">Archived</span>';
    return '<span class="cc-badge bg-amber-500/15 text-amber-500 border-amber-500/30">Draft</span>';
  }

  function diffBadge(diff) {
    const d = String(diff || "medium").toLowerCase();
    const cls = d === "hard" ? "cc-badge-hard" : d === "easy" ? "cc-badge-easy" : "cc-badge-medium";
    return `<span class="${cls} capitalize">${esc(d)}</span>`;
  }

  function getCsrf() {
    const m = document.querySelector('meta[name="csrf-token"]');
    return m ? m.getAttribute("content") : "";
  }

  /**
   * Multipart FormData upload with real XHR progress callback & CSRF token.
   */
  function uploadWithProgress(url, formData, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url, true);
      xhr.withCredentials = true;
      const csrf = getCsrf();
      if (csrf) xhr.setRequestHeader("X-CSRF-Token", csrf);

      xhr.upload.addEventListener("progress", (ev) => {
        if (ev.lengthComputable && typeof onProgress === "function") {
          onProgress(Math.round((100 * ev.loaded) / ev.total));
        }
      });

      xhr.onload = () => {
        let data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch (_) {}
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data);
        } else {
          reject(new Error(data.error || `Upload failed (${xhr.status})`));
        }
      };

      xhr.onerror = () => reject(new Error("Network error while uploading file."));
      xhr.send(formData);
    });
  }

  /**
   * Render a crisp modal previewing one or more questions exactly as students experience them.
   */
  function openQuestionsPreviewModal(title, questions) {
    let modal = document.getElementById("apt-admin-preview-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "apt-admin-preview-modal";
      modal.className = "fixed inset-0 z-50 hidden items-center justify-center bg-black/65 p-4";
      modal.innerHTML = `
        <div class="cc-card max-w-3xl w-full max-h-[88vh] flex flex-col overflow-hidden cc-modal-in">
          <div class="px-5 py-3.5 border-b border-line flex items-center justify-between gap-2">
            <h3 id="apt-prev-title" class="text-sm font-semibold text-ink">Student Preview</h3>
            <button id="apt-prev-close" type="button" class="cc-btn-ghost text-xs px-2 py-1">Close</button>
          </div>
          <div id="apt-prev-body" class="p-5 overflow-y-auto space-y-4"></div>
        </div>`;
      document.body.appendChild(modal);
      document.getElementById("apt-prev-close").addEventListener("click", () => {
        modal.classList.add("hidden");
        modal.classList.remove("flex");
      });
      modal.addEventListener("click", (e) => {
        if (e.target === modal) {
          modal.classList.add("hidden");
          modal.classList.remove("flex");
        }
      });
    }

    document.getElementById("apt-prev-title").textContent = title || "Student Preview";
    const body = document.getElementById("apt-prev-body");
    if (!questions || !questions.length) {
      body.innerHTML = '<p class="text-xs text-ink-muted text-center py-6">No questions to preview.</p>';
    } else {
      body.innerHTML = questions
        .map((q, idx) => {
          const optsHtml =
            q.question_type === "numerical"
              ? `<div class="rounded-md border border-line bg-canvas px-3 py-2 text-xs text-ink-muted">Numerical Answer Box (Expected: <strong class="text-emerald-500">${esc(q.numerical_answer ?? "Unset")}</strong>)</div>`
              : `<div class="space-y-1.5">${(q.options || [])
                  .map((o, oi) => {
                    const isRight = Number(q.correct_option_index) === oi;
                    return `<div class="flex items-center gap-2.5 rounded-md border px-3 py-2 text-xs ${
                      isRight ? "border-emerald-500/40 bg-emerald-500/10 text-ink" : "border-line bg-elevated text-ink-muted"
                    }">
                      <span class="w-5 h-5 rounded border border-line bg-surface flex items-center justify-center text-[11px] font-bold">${String.fromCharCode(65 + oi)}</span>
                      <span class="flex-1">${esc(o)}</span>
                      ${isRight ? '<span class="text-[10px] font-semibold text-emerald-500">KEY</span>' : ""}
                    </div>`;
                  })
                  .join("")}</div>`;

          const visHtml = window.AptitudeUI && q.visual_spec ? AptitudeUI.renderVisual(q.visual_spec) : "";
          return `
            <div class="rounded-lg border border-line bg-surface p-4 space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div class="flex items-center gap-2">
                  <span class="font-mono text-ink-faint">Q${idx + 1}</span>
                  ${diffBadge(q.difficulty)}
                  <span class="cc-badge-neutral uppercase">${esc(q.question_type || "mcq")}</span>
                  ${q.topic_title ? `<span class="text-ink-muted">${esc(q.topic_title)}</span>` : ""}
                </div>
                ${q.source_page_number ? `<span class="cc-badge-neutral">PDF p.${q.source_page_number}</span>` : ""}
              </div>
              <p class="text-sm text-ink font-medium whitespace-pre-line">${esc(q.prompt)}</p>
              ${visHtml}
              ${optsHtml}
              ${
                q.explanation
                  ? `<div class="rounded-md border border-line bg-elevated p-3 text-xs text-ink-muted"><strong class="text-ink">Explanation:</strong> ${esc(q.explanation)}</div>`
                  : '<div class="text-[11px] text-amber-500">No explanation attached yet.</div>'
              }
            </div>`;
        })
        .join("");
    }
    modal.classList.remove("hidden");
    modal.classList.add("flex");
  }

  return {
    statusBadge,
    diffBadge,
    uploadWithProgress,
    openQuestionsPreviewModal,
  };
})();
