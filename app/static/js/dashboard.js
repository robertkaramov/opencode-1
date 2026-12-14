(function () {
  "use strict";

  var config = window.APP_CONFIG || {};
  var refreshIntervalMs = Math.max(1000, Number(config.refreshIntervalMs) || 2000);
  var snapshotUrl = "/api/v1/system";
  var platformNames = { macos: "macOS", linux: "Linux", windows: "Windows" };

  var timerId = null;
  var isFetching = false;

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    var node = byId(id);
    if (node) node.textContent = value;
  }

  function severity(percent) {
    if (percent >= 90) return "critical";
    if (percent >= 70) return "warn";
    return "ok";
  }

  function setBar(id, percent) {
    var node = byId(id);
    if (!node) return;
    var clamped = Math.max(0, Math.min(100, Number(percent) || 0));
    node.style.width = clamped + "%";
    node.dataset.level = severity(clamped);
  }

  function formatBytes(bytes) {
    var value = Number(bytes);
    if (!isFinite(value) || value <= 0) return "0 Б";
    var units = ["Б", "КБ", "МБ", "ГБ", "ТБ", "ПБ"];
    var size = value;
    var index = 0;
    while (size >= 1024 && index < units.length - 1) {
      size /= 1024;
      index += 1;
    }
    var digits = index === 0 || size >= 100 ? 0 : 1;
    return size.toFixed(digits) + " " + units[index];
  }

  function formatRate(bytesPerSecond) {
    return formatBytes(bytesPerSecond) + "/с";
  }

  function formatPercent(value) {
    return (Number(value) || 0).toFixed(1) + "%";
  }

  function renderCores(corePercents) {
    var container = byId("cpu-cores");
    if (!container) return;

    var fragment = document.createDocumentFragment();
    (corePercents || []).forEach(function (rawValue, index) {
      var value = Number(rawValue) || 0;

      var row = document.createElement("div");
      row.className = "core";

      var label = document.createElement("span");
      label.className = "core-label";
      label.textContent = "C" + index;

      var track = document.createElement("span");
      track.className = "core-track";
      var fill = document.createElement("span");
      fill.className = "core-fill";
      fill.style.width = Math.min(100, value) + "%";
      fill.dataset.level = severity(value);
      track.appendChild(fill);

      var amount = document.createElement("span");
      amount.className = "core-value";
      amount.textContent = formatPercent(value);

      row.append(label, track, amount);
      fragment.appendChild(row);
    });
    container.replaceChildren(fragment);
  }

  function renderCpu(cpu) {
    setText("cpu-percent", formatPercent(cpu.percent).replace("%", ""));
    setBar("cpu-bar", cpu.percent);

    var details = [
      (cpu.logical_cores || 0) + " потоков",
      (cpu.physical_cores || 0) + " физ. ядер"
    ];
    if (cpu.frequency_mhz) details.push(Math.round(cpu.frequency_mhz) + " МГц");
    if (Array.isArray(cpu.load_average)) {
      details.push("LA " + cpu.load_average.map(function (value) {
        return Number(value).toFixed(2);
      }).join(" / "));
    }
    setText("cpu-meta", details.join(" · "));
    renderCores(cpu.per_core_percent || []);
  }

  function renderMemory(memory) {
    setText("memory-used", formatBytes(memory.used_bytes));
    setText("memory-total", "из " + formatBytes(memory.total_bytes));
    setBar("memory-bar", memory.percent);
    setText("memory-percent", formatPercent(memory.percent));
    setText("memory-free", formatBytes(memory.available_bytes));
    setText("memory-meta", formatPercent(memory.percent) + " занято");

    var swap = Number(memory.swap_total_bytes) > 0
      ? formatBytes(memory.swap_used_bytes) + " / " + formatBytes(memory.swap_total_bytes)
      : "не используется";
    setText("memory-swap", swap);
  }

  function renderPartitions(partitions) {
    var list = byId("disk-partitions");
    if (!list) return;

    var fragment = document.createDocumentFragment();
    (partitions || []).forEach(function (partition) {
      var item = document.createElement("li");
      item.className = "partition";

      var head = document.createElement("div");
      head.className = "partition-head";

      var mount = document.createElement("span");
      mount.className = "partition-mount";
      mount.textContent = partition.mount_point;
      mount.title = partition.device + " (" + partition.filesystem + ")";

      var size = document.createElement("span");
      size.className = "partition-size";
      size.textContent = formatBytes(partition.used_bytes) + " / " + formatBytes(partition.total_bytes);

      head.append(mount, size);

      var track = document.createElement("div");
      track.className = "bar bar-sm";
      var fill = document.createElement("span");
      fill.className = "bar-fill";
      fill.style.width = Math.min(100, Math.max(0, Number(partition.percent) || 0)) + "%";
      fill.dataset.level = severity(Number(partition.percent) || 0);
      track.appendChild(fill);

      item.append(head, track);
      fragment.appendChild(item);
    });
    list.replaceChildren(fragment);
  }

  function renderDisk(disk) {
    setText("disk-used", formatBytes(disk.used_bytes));
    setText("disk-total", "из " + formatBytes(disk.total_bytes));
    setBar("disk-bar", disk.percent);
    setText("disk-meta", "основной том · " + formatPercent(disk.percent));

    setText(
      "disk-io",
      disk.io
        ? "Чтение " + formatRate(disk.io.read_bytes_per_sec) + " · Запись " + formatRate(disk.io.write_bytes_per_sec)
        : "Дисковый I/O недоступен"
    );

    renderPartitions(disk.partitions || []);
  }

  function metricCell(value, maxValue, kind) {
    var cell = document.createElement("td");
    cell.className = "num metric-cell metric-" + kind;

    var label = document.createElement("span");
    label.textContent = formatPercent(value);

    var track = document.createElement("span");
    track.className = "meter";
    var fill = document.createElement("span");
    fill.className = "meter-fill";
    fill.style.width = Math.max(2, Math.min(100, ((Number(value) || 0) / maxValue) * 100)) + "%";
    track.appendChild(fill);

    cell.append(label, track);
    return cell;
  }

  function renderProcesses(processes) {
    var tbody = byId("process-rows");
    if (!tbody) return;

    if (!processes || processes.length === 0) {
      var emptyRow = document.createElement("tr");
      var emptyCell = document.createElement("td");
      emptyCell.colSpan = 6;
      emptyCell.className = "empty";
      emptyCell.textContent = "Нет данных о процессах";
      emptyRow.appendChild(emptyCell);
      tbody.replaceChildren(emptyRow);
      return;
    }

    var maxCpu = Math.max.apply(null, [1].concat(processes.map(function (item) {
      return Number(item.cpu_percent) || 0;
    })));
    var maxMemory = Math.max.apply(null, [1].concat(processes.map(function (item) {
      return Number(item.memory_percent) || 0;
    })));

    var fragment = document.createDocumentFragment();
    processes.forEach(function (proc) {
      var row = document.createElement("tr");

      var pid = document.createElement("td");
      pid.className = "mono";
      pid.textContent = proc.pid;

      var name = document.createElement("td");
      name.className = "process-name";
      name.textContent = proc.name;
      name.title = proc.name;

      var user = document.createElement("td");
      user.className = "process-user";
      user.textContent = proc.user || "—";

      var rss = document.createElement("td");
      rss.className = "num mono";
      rss.textContent = formatBytes(proc.rss_bytes);

      row.append(
        pid,
        name,
        user,
        metricCell(proc.cpu_percent, maxCpu, "cpu"),
        metricCell(proc.memory_percent, maxMemory, "memory"),
        rss
      );
      fragment.appendChild(row);
    });

    tbody.replaceChildren(fragment);
  }

  function setStatus(state, message) {
    var chip = byId("refresh-state");
    if (!chip) return;
    chip.dataset.state = state;
    chip.textContent = message;
  }

  function showError(message) {
    var banner = byId("error-banner");
    if (!banner) return;
    banner.textContent = message;
    banner.hidden = false;
  }

  function hideError() {
    var banner = byId("error-banner");
    if (banner) banner.hidden = true;
  }

  function render(snapshot) {
    setText("hostname", snapshot.hostname || "unknown");
    setText("platform-badge", platformNames[snapshot.platform] || snapshot.platform || "—");
    renderCpu(snapshot.cpu || {});
    renderMemory(snapshot.memory || {});
    renderDisk(snapshot.disk || {});
    renderProcesses(snapshot.processes || []);
  }

  async function refresh() {
    if (isFetching) return;
    isFetching = true;

    try {
      var response = await fetch(snapshotUrl, {
        headers: { Accept: "application/json" },
        cache: "no-store"
      });

      if (!response.ok) {
        if (response.status === 401) {
          setStatus("error", "нужен вход");
          window.location.assign("/login?next=" + encodeURIComponent(window.location.pathname));
          return;
        }
        var message = "Сервер вернул статус " + response.status;
        try {
          var body = await response.json();
          if (body && body.message) message = body.message;
        } catch (ignored) {
          /* error body is not JSON */
        }
        throw new Error(message);
      }

      var snapshot = await response.json();
      render(snapshot);
      hideError();
      setStatus("ok", "онлайн");
      setText("last-updated", new Date(snapshot.collected_at || Date.now()).toLocaleTimeString("ru-RU"));
    } catch (error) {
      setStatus("error", "ошибка");
      showError("Не удалось получить метрики: " + error.message);
    } finally {
      isFetching = false;
    }
  }

  function start() {
    if (!byId("cpu-percent") || !byId("process-rows")) return;

    refresh();
    if (timerId !== null) window.clearInterval(timerId);
    timerId = window.setInterval(function () {
      if (document.visibilityState === "visible") refresh();
    }, refreshIntervalMs);

    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible") refresh();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
