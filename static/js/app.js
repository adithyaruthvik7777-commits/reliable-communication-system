(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  let berChart = null;
  let compressionChart = null;

  function showToast(message, ms = 3200) {
    const el = $("#toast");
    el.textContent = message;
    el.hidden = false;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => {
      el.hidden = true;
    }, ms);
  }

  function activatePanel(id) {
    $$(".panel").forEach((p) => p.classList.toggle("is-active", p.id === `panel-${id}`));
    $$(".nav-link").forEach((b) => b.classList.toggle("is-active", b.dataset.panel === id));
    history.replaceState(null, "", `#${id}`);
  }

  function bindNav() {
    $$(".nav-link").forEach((btn) => {
      btn.addEventListener("click", () => activatePanel(btn.dataset.panel));
    });
    $$("[data-goto]").forEach((btn) => {
      btn.addEventListener("click", () => activatePanel(btn.dataset.goto));
    });
    const hash = location.hash.replace("#", "");
    if (hash && $(`#panel-${hash}`)) activatePanel(hash);
  }

  function bindSliders(root = document) {
    $$("input[type=range]", root).forEach((input) => {
      const out = $(`output[data-for="${input.name}"]`, input.closest("form") || root);
      const sync = () => {
        if (!out) return;
        const v = Number(input.value);
        out.textContent = input.step.includes(".") ? v.toFixed(2) : String(v);
      };
      input.addEventListener("input", sync);
      sync();
    });
  }

  function fmt(n, digits = 4) {
    if (n == null || Number.isNaN(n)) return "—";
    if (typeof n !== "number") return String(n);
    if (Number.isInteger(n)) return String(n);
    return n.toFixed(digits);
  }

  function metricCards(metrics) {
    const items = [
      ["BER", fmt(metrics.ber)],
      ["Accuracy", fmt(metrics.accuracy)],
      ["Code rate", fmt(metrics.code_rate)],
      ["Compression", fmt(metrics.compression_ratio)],
      ["Channel bits", metrics.channel_bits],
      ["Bits flipped", metrics.bits_flipped],
    ];
    return `<div class="metric-grid">${items
      .map(
        ([label, value]) =>
          `<div class="metric"><span class="label">${label}</span><span class="value">${value}</span></div>`
      )
      .join("")}</div>`;
  }

  async function postJSON(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || res.statusText || "Request failed");
    return data;
  }

  async function postForm(url, formData) {
    const res = await fetch(url, { method: "POST", body: formData });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || res.statusText || "Request failed");
    return data;
  }

  function setLoading(form, loading) {
    const btn = $("button[type=submit]", form);
    if (!btn) return;
    btn.disabled = loading;
    btn.dataset.label ??= btn.textContent;
    btn.textContent = loading ? "Running…" : btn.dataset.label;
  }

  function formValues(form) {
    const fd = new FormData(form);
    return Object.fromEntries(fd.entries());
  }

  /* ---------- Text ---------- */
  $("#text-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const v = formValues(form);
    setLoading(form, true);
    try {
      const data = await postJSON("/api/simulate/text", {
        text: v.text,
        source_coding: v.source_coding,
        channel_coding: v.channel_coding,
        noise_p: Number(v.noise_p),
        repetition_n: Number(v.repetition_n),
        seed: v.seed === "" ? null : Number(v.seed),
      });
      const badge = data.match
        ? `<span class="badge ok">Exact match</span>`
        : `<span class="badge bad">Mismatch</span>`;
      $("#text-results").innerHTML = `
        <div style="display:flex;justify-content:space-between;gap:1rem;align-items:center;flex-wrap:wrap">
          <strong>Recovered message</strong>
          ${badge}
        </div>
        ${metricCards(data.metrics)}
        <p class="label" style="margin:0 0 .35rem;font-size:.75rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)">Original</p>
        <div class="text-block">${escapeHtml(data.original_text)}</div>
        <p class="label" style="margin:1rem 0 .35rem;font-size:.75rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)">Recovered</p>
        <div class="text-block">${escapeHtml(data.recovered_text || "(empty)")}</div>
        <p class="bit-preview">Source bits: ${escapeHtml(data.preview.source_bits_sample)}…</p>
        <p class="bit-preview">Noisy bits: ${escapeHtml(data.preview.noisy_bits_sample)}…</p>
      `;
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(form, false);
    }
  });

  /* ---------- Image ---------- */
  $("#image-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    const useSample = form.use_sample.checked;
    fd.set("use_sample", useSample ? "true" : "false");
    if (useSample) fd.delete("file");
    setLoading(form, true);
    try {
      const data = await postForm("/api/simulate/image", fd);
      $("#image-results").innerHTML = `
        ${metricCards(data.metrics)}
        <div class="compare-box">
          <div class="pair">
            <figure>
              <img src="${data.original_image}" alt="Original" />
              <figcaption>Original (grayscale, resized)</figcaption>
            </figure>
            <figure>
              <img src="${data.reconstructed_image}" alt="Reconstructed" />
              <figcaption>Reconstructed after BSC (p=${data.noise_p})</figcaption>
            </figure>
          </div>
        </div>
      `;
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(form, false);
    }
  });

  /* ---------- Video ---------- */
  $("#video-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    const useSample = form.use_sample.checked;
    fd.set("use_sample", useSample ? "true" : "false");
    if (useSample) fd.delete("file");
    setLoading(form, true);
    showToast("Processing frames… this can take a moment.");
    try {
      const data = await postForm("/api/simulate/video", fd);
      const frames = data.frames
        .map(
          (f) => `
        <article>
          <h3 style="font-family:var(--font-display);margin:0 0 .5rem">Frame ${f.index}</h3>
          ${metricCards(f.metrics)}
          <div class="compare-box">
            <div class="pair">
              <figure>
                <img src="${f.original_image}" alt="Frame ${f.index} original" />
                <figcaption>Original</figcaption>
              </figure>
              <figure>
                <img src="${f.reconstructed_image}" alt="Frame ${f.index} reconstructed" />
                <figcaption>Reconstructed</figcaption>
              </figure>
            </div>
          </div>
        </article>`
        )
        .join("");
      $("#video-results").innerHTML = `<div class="frame-stack">${frames}</div>`;
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(form, false);
    }
  });

  /* ---------- BER ---------- */
  $("#ber-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const v = formValues(form);
    setLoading(form, true);
    try {
      const data = await postJSON("/api/ber-curve", {
        text: v.text,
        source_coding: v.source_coding,
        repetition_n: Number(v.repetition_n),
        noise_levels: [0.01, 0.05, 0.1, 0.15, 0.2],
        seed: 42,
      });
      renderBerChart(data);
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(form, false);
    }
  });

  function renderBerChart(data) {
    const ctx = $("#ber-chart");
    if (berChart) berChart.destroy();
    berChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: data.noise_levels,
        datasets: [
          {
            label: "Uncoded",
            data: data.curves.none,
            borderColor: "#c45c26",
            backgroundColor: "rgba(196,92,38,.15)",
            tension: 0.25,
          },
          {
            label: "Hamming (7,4)",
            data: data.curves.hamming,
            borderColor: "#0d8f7a",
            backgroundColor: "rgba(13,143,122,.12)",
            tension: 0.25,
          },
          {
            label: "Repetition",
            data: data.curves.repetition,
            borderColor: "#147a9e",
            backgroundColor: "rgba(20,122,158,.12)",
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: {
          legend: { position: "bottom" },
          title: { display: true, text: "Bit Error Rate vs Noise Probability" },
        },
        scales: {
          x: { title: { display: true, text: "Noise p" } },
          y: { title: { display: true, text: "BER" }, beginAtZero: true },
        },
      },
    });
  }

  /* ---------- Compression ---------- */
  $("#compression-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.currentTarget;
    const v = formValues(form);
    setLoading(form, true);
    try {
      const data = await postJSON("/api/compression", { text: v.text });
      renderCompression(data);
    } catch (err) {
      showToast(err.message);
    } finally {
      setLoading(form, false);
    }
  });

  function renderCompression(data) {
    const ctx = $("#compression-chart");
    if (compressionChart) compressionChart.destroy();
    compressionChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels: data.methods.map((m) => m.name),
        datasets: [
          {
            label: "Compression ratio",
            data: data.methods.map((m) => m.compression_ratio),
            backgroundColor: ["#8aa0ad", "#0d8f7a", "#147a9e"],
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: false },
          title: { display: true, text: `Original bits: ${data.original_bits}` },
        },
        scales: {
          y: { beginAtZero: true, title: { display: true, text: "Ratio (higher = better)" } },
        },
      },
    });

    $("#compression-table").innerHTML = `
      <table class="table">
        <thead>
          <tr><th>Method</th><th>Compressed bits</th><th>Ratio</th></tr>
        </thead>
        <tbody>
          ${data.methods
            .map(
              (m) =>
                `<tr><td>${escapeHtml(m.name)}</td><td>${m.compressed_bits}</td><td>${fmt(
                  m.compression_ratio,
                  3
                )}</td></tr>`
            )
            .join("")}
        </tbody>
      </table>`;
  }

  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  // Uncheck sample when user picks a file
  ["image-form", "video-form"].forEach((id) => {
    const form = document.getElementById(id);
    const file = form.querySelector('input[type="file"]');
    const sample = form.querySelector('input[name="use_sample"]');
    file.addEventListener("change", () => {
      if (file.files?.length) sample.checked = false;
    });
  });

  bindNav();
  bindSliders();
})();
