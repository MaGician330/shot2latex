(function () {
  "use strict";

  var MAX_BYTES = 10 * 1024 * 1024;
  var ALLOWED = ["image/png", "image/jpeg", "image/jpg", "image/bmp", "image/x-ms-bmp"];

  var els = {
    layout: document.getElementById("layout"),
    dropzone: document.getElementById("dropzone"),
    fileInput: document.getElementById("fileInput"),
    pickLink: document.getElementById("pickLink"),
    imageCard: document.getElementById("imageCard"),
    previewImage: document.getElementById("previewImage"),
    imageMeta: document.getElementById("imageMeta"),
    changeBtn: document.getElementById("changeBtn"),
    previewBox: document.getElementById("previewBox"),
    statusLine: document.getElementById("statusLine"),
    resultTag: document.getElementById("resultTag"),
    copyBtn: document.getElementById("copyBtn"),
    clearBtn: document.getElementById("clearBtn"),
    elapsed: document.getElementById("elapsed"),
    latexOutput: document.getElementById("latexOutput"),
    engineSelect: document.getElementById("engineSelect"),
    engineHint: document.getElementById("engineHint"),
    toast: document.getElementById("toast")
  };

  var state = { file: null, latex: "", objectUrl: "", busy: false, engine: "" };

  function toast(message) {
    els.toast.textContent = message;
    els.toast.classList.add("show");
    window.clearTimeout(toast._timer);
    toast._timer = window.setTimeout(function () {
      els.toast.classList.remove("show");
    }, 1800);
  }

  function setStatus(text, kind) {
    els.statusLine.textContent = text || "";
    els.statusLine.className = "status-line" + (kind ? " " + kind : "");
  }

  function formatSize(bytes) {
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1048576) return (bytes / 1024).toFixed(0) + " KB";
    return (bytes / 1048576).toFixed(2) + " MB";
  }

  function renderPreview(latex) {
    var box = els.previewBox;
    box.textContent = "";
    if (!latex) {
      var placeholder = document.createElement("span");
      placeholder.className = "placeholder";
      placeholder.textContent = "公式预览会显示在这里";
      box.appendChild(placeholder);
      return;
    }
    if (window.katex) {
      try {
        window.katex.render(latex, box, { displayMode: true, throwOnError: false, strict: false });
        return;
      } catch (err) {
        /* fall through to plain text */
      }
    }
    var fallback = document.createElement("div");
    fallback.className = "fallback";
    fallback.textContent = latex;
    box.appendChild(fallback);
  }

  function resetResultPanel(text) {
    els.resultTag.textContent = text;
    els.elapsed.textContent = "";
    els.latexOutput.value = "";
    els.copyBtn.disabled = true;
    els.clearBtn.disabled = true;
    state.latex = "";
    renderPreview("");
  }

  function showImage(file) {
    if (state.objectUrl) URL.revokeObjectURL(state.objectUrl);
    state.objectUrl = URL.createObjectURL(file);
    els.previewImage.src = state.objectUrl;
    els.previewImage.alt = file.name || "剪贴板图片";
    els.imageMeta.textContent = (file.type || "image") + " · " + formatSize(file.size);
    els.imageCard.hidden = false;
    els.dropzone.style.display = "none";
    els.layout.classList.add("two-col");
  }

  function clearAll() {
    state.file = null;
    if (state.objectUrl) {
      URL.revokeObjectURL(state.objectUrl);
      state.objectUrl = "";
    }
    els.previewImage.removeAttribute("src");
    els.imageCard.hidden = true;
    els.dropzone.style.display = "";
    els.layout.classList.remove("two-col");
    els.fileInput.value = "";
    resetResultPanel("等待图片");
    setStatus("请上传或粘贴公式截图");
  }

  function recognize(file) {
    if (state.busy) return;
    state.busy = true;
    els.copyBtn.disabled = true;
    els.clearBtn.disabled = true;
    els.resultTag.textContent = "识别中";
    setStatus("正在识别，首次加载模型可能需要几秒…", "busy");
    els.elapsed.textContent = "";

    var form = new FormData();
    form.append("file", file, file.name || "clipboard.png");
    if (state.engine) form.append("engine", state.engine);

    fetch("/api/recognize", { method: "POST", body: form })
      .then(function (response) {
        return response.json().catch(function () { return {}; })
          .then(function (body) { return { ok: response.ok, body: body }; });
      })
      .then(function (result) {
        if (!result.ok) {
          throw new Error(result.body.detail || "识别失败，请重试");
        }
        state.latex = result.body.latex || "";
        els.latexOutput.value = state.latex;
        els.copyBtn.disabled = !state.latex;
        els.clearBtn.disabled = false;
        els.resultTag.textContent = "类型：公式";
        els.elapsed.textContent = (result.body.elapsed_ms || 0) + " ms · " + (result.body.engine || "");
        setStatus("识别完成，可调整代码后复制");
        renderPreview(state.latex);
      })
      .catch(function (error) {
        var message = error && error.message ? error.message : "识别失败";
        if (error instanceof TypeError) {
          message = "无法连接本地服务，请确认已运行 start.bat";
        }
        resetResultPanel("识别失败");
        setStatus(message, "error");
      })
      .finally(function () {
        state.busy = false;
      });
  }

  function handleFile(file) {
    if (!file) return;
    var type = (file.type || "").toLowerCase();
    if (ALLOWED.indexOf(type) === -1) {
      setStatus("不支持的文件类型：" + (type || "未知") + "，请使用 png / jpg / bmp 图片", "error");
      toast("请选择 png / jpg / bmp 图片");
      return;
    }
    if (file.size > MAX_BYTES) {
      setStatus("图片过大（" + formatSize(file.size) + "），上限 10MB", "error");
      toast("图片超过 10MB");
      return;
    }
    state.file = file;
    showImage(file);
    recognize(file);
  }

  function openPicker(event) {
    if (event) event.stopPropagation();
    els.fileInput.click();
  }

  els.dropzone.addEventListener("click", openPicker);
  els.pickLink.addEventListener("click", openPicker);
  els.dropzone.addEventListener("keydown", function (event) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openPicker();
    }
  });
  els.fileInput.addEventListener("change", function () {
    if (els.fileInput.files && els.fileInput.files[0]) handleFile(els.fileInput.files[0]);
  });
  els.changeBtn.addEventListener("click", openPicker);

  ["dragenter", "dragover"].forEach(function (name) {
    els.dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      els.dropzone.classList.add("dragging");
    });
  });
  ["dragleave", "drop"].forEach(function (name) {
    els.dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      els.dropzone.classList.remove("dragging");
    });
  });
  els.dropzone.addEventListener("drop", function (event) {
    var files = event.dataTransfer && event.dataTransfer.files;
    if (files && files.length) handleFile(files[0]);
  });
  document.addEventListener("dragover", function (event) { event.preventDefault(); });
  document.addEventListener("drop", function (event) { event.preventDefault(); });

  document.addEventListener("paste", function (event) {
    var items = (event.clipboardData && event.clipboardData.items) || [];
    for (var i = 0; i < items.length; i += 1) {
      if (items[i].kind === "file" && items[i].type.indexOf("image/") === 0) {
        var file = items[i].getAsFile();
        if (file) {
          event.preventDefault();
          handleFile(file);
          toast("已从剪贴板获取图片");
          return;
        }
      }
    }
  });

  function fallbackCopy(text) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "readonly");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (err) {
      ok = false;
    }
    document.body.removeChild(area);
    return ok;
  }

  els.copyBtn.addEventListener("click", function () {
    var text = els.latexOutput.value.trim();
    if (!text) return;
    state.latex = text;
    renderPreview(text);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text)
        .then(function () { toast("已复制 LaTeX"); })
        .catch(function () {
          toast(fallbackCopy(text) ? "已复制 LaTeX" : "复制失败，请手动选择文本");
        });
    } else {
      toast(fallbackCopy(text) ? "已复制 LaTeX" : "复制失败，请手动选择文本");
    }
  });

  els.latexOutput.addEventListener("input", function () {
    state.latex = els.latexOutput.value;
    els.copyBtn.disabled = !state.latex.trim();
  });

  els.clearBtn.addEventListener("click", clearAll);

  function loadStatus() {
    fetch("/api/status")
      .then(function (response) { return response.json(); })
      .then(function (data) {
        var engines = data.engines || [];
        els.engineSelect.textContent = "";
        var current = data.engine || "rapid_latex";
        engines.forEach(function (engine) {
          var option = document.createElement("option");
          option.value = engine.name;
          option.textContent = engine.available ? engine.label : engine.label + "（不可用）";
          option.disabled = !engine.available;
          els.engineSelect.appendChild(option);
        });
        els.engineSelect.value = current;
        state.engine = current;
        var active = engines.filter(function (engine) { return engine.name === current; })[0];
        if (data.loading) {
          setStatus("正在加载本地模型，请稍等…", "busy");
        } else if (data.error) {
          setStatus("引擎未就绪：" + data.error, "error");
        } else if (active && active.available) {
          els.engineHint.textContent = "当前引擎：" + active.label + "，图片仅在本机处理。";
        }
      })
      .catch(function () {
        setStatus("无法连接本地服务，请确认已运行 start.bat", "error");
      });
  }

  els.engineSelect.addEventListener("change", function () {
    state.engine = els.engineSelect.value;
    var label = els.engineSelect.options[els.engineSelect.selectedIndex].textContent;
    els.engineHint.textContent = "当前引擎：" + label + "（仅本次会话生效）";
    if (state.file) recognize(state.file);
  });

  resetResultPanel("等待图片");
  loadStatus();
  window.setTimeout(loadStatus, 2500);
})();
