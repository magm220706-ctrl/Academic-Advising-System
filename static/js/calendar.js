/**
 * Advisio Interactive Calendar Widget
 * Renders monthly calendar grids with real appointment/availability indicators.
 */
(function () {
  "use strict";

  const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
  ];

  function pad2(num) {
    return String(num).padStart(2, "0");
  }

  function toIsoDate(year, monthIndex, day) {
    return `${year}-${pad2(monthIndex + 1)}-${pad2(day)}`;
  }

  function initCalendar(root) {
    const eventsScriptId = root.getAttribute("data-events-id");
    const todayIso = root.getAttribute("data-today") || "";
    const selectableMode = root.getAttribute("data-mode") || "overview";

    let events = [];
    if (eventsScriptId) {
      const el = document.getElementById(eventsScriptId);
      if (el) {
        try {
          events = JSON.parse(el.textContent || "[]");
        } catch (_err) {
          events = [];
        }
      }
    }

    const eventsByDate = new Map();
    events.forEach((ev) => {
      if (!eventsByDate.has(ev.date)) {
        eventsByDate.set(ev.date, []);
      }
      eventsByDate.get(ev.date).push(ev);
    });

    const initialParts = (root.getAttribute("data-selected-date") || todayIso || "2026-12-12").split("-");
    let viewYear = Number(initialParts[0]) || 2026;
    let viewMonth = (Number(initialParts[1]) || 1) - 1;
    let selectedIso = root.getAttribute("data-selected-date") || todayIso;

    const monthLabelEl = root.querySelector("[data-cal-month]");
    const gridEl = root.querySelector("[data-cal-days]");
    const weekdaysEl = root.querySelector("[data-cal-weekdays]");
    const detailEl = root.querySelector("[data-cal-detail]");
    const prevBtn = root.querySelector("[data-cal-prev]");
    const nextBtn = root.querySelector("[data-cal-next]");
    const todayBtn = root.querySelector("[data-cal-today]");

    if (weekdaysEl) {
      weekdaysEl.innerHTML = WEEKDAYS.map(
        (day) => `<div class="calendar-weekday">${day}</div>`
      ).join("");
    }

    function renderDayDetail(isoDate) {
      if (!detailEl) return;
      const dayEvents = eventsByDate.get(isoDate) || [];
      const [y, m, d] = isoDate.split("-");
      const readable = `${MONTHS[Number(m) - 1]} ${Number(d)}, ${y}`;

      if (dayEvents.length === 0) {
        detailEl.innerHTML = `
          <div style="font-size:0.84rem;font-weight:600;">${readable}</div>
          <div class="text-muted" style="font-size:0.82rem;">No advising sessions or open slots scheduled on this date.</div>
        `;
        return;
      }

      const itemsHtml = dayEvents
        .map((ev) => {
          const badgeClass =
            ev.type === "booked"
              ? "badge--booked"
              : ev.type === "canceled"
              ? "badge--canceled"
              : ev.type === "completed"
              ? "badge--completed"
              : "badge--available";
          return `
            <div class="day-event-item">
              <div style="min-width:0;">
                <div style="font-size:0.84rem;font-weight:600;">${escapeHtml(ev.title)}</div>
                <div class="text-muted" style="font-size:0.78rem;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(ev.subtitle || "")}</div>
              </div>
              <span class="badge ${badgeClass}">${escapeHtml(ev.status || "")}</span>
            </div>
          `;
        })
        .join("");

      detailEl.innerHTML = `
        <div style="font-size:0.84rem;font-weight:600;">${readable}</div>
        ${itemsHtml}
      `;
    }

    function escapeHtml(text) {
      const div = document.createElement("div");
      div.textContent = text;
      return div.innerHTML;
    }

    function render() {
      if (monthLabelEl) {
        monthLabelEl.textContent = `${MONTHS[viewMonth]} ${viewYear}`;
      }
      if (!gridEl) return;

      const firstDayWeekday = new Date(viewYear, viewMonth, 1).getDay();
      const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
      const daysInPrevMonth = new Date(viewYear, viewMonth, 0).getDate();

      const cells = [];
      for (let i = firstDayWeekday - 1; i >= 0; i -= 1) {
        const dayNum = daysInPrevMonth - i;
        const prevMonth = viewMonth === 0 ? 11 : viewMonth - 1;
        const prevYear = viewMonth === 0 ? viewYear - 1 : viewYear;
        cells.push({
          iso: toIsoDate(prevYear, prevMonth, dayNum),
          day: dayNum,
          outside: true,
        });
      }

      for (let d = 1; d <= daysInMonth; d += 1) {
        cells.push({
          iso: toIsoDate(viewYear, viewMonth, d),
          day: d,
          outside: false,
        });
      }

      const trailing = (7 - (cells.length % 7)) % 7;
      for (let t = 1; t <= trailing; t += 1) {
        const nextMonth = viewMonth === 11 ? 0 : viewMonth + 1;
        const nextYear = viewMonth === 11 ? viewYear + 1 : viewYear;
        cells.push({
          iso: toIsoDate(nextYear, nextMonth, t),
          day: t,
          outside: true,
        });
      }

      gridEl.innerHTML = cells
        .map((cell) => {
          const dayEvents = eventsByDate.get(cell.iso) || [];
          const hasBooked = dayEvents.some((e) => e.type === "booked");
          const hasAvail = dayEvents.some((e) => e.type === "available");
          const hasCanceled = dayEvents.some((e) => e.type === "canceled");

          const dots = [];
          if (hasBooked) dots.push('<span class="cal-dot cal-dot--booked"></span>');
          if (hasAvail) dots.push('<span class="cal-dot cal-dot--available"></span>');
          if (hasCanceled) dots.push('<span class="cal-dot cal-dot--canceled"></span>');

          const classes = ["calendar-day"];
          if (cell.outside) classes.push("is-outside");
          if (cell.iso === todayIso) classes.push("is-today");
          if (cell.iso === selectedIso) classes.push("is-selected");

          return `
            <button type="button"
              class="${classes.join(" ")}"
              data-cal-date="${cell.iso}"
              aria-label="${cell.iso}${dayEvents.length ? `, ${dayEvents.length} items` : ""}"
              aria-pressed="${cell.iso === selectedIso ? "true" : "false"}">
              <span class="tabular">${cell.day}</span>
              <span class="calendar-dots" aria-hidden="true">${dots.join("")}</span>
            </button>
          `;
        })
        .join("");

      gridEl.querySelectorAll("[data-cal-date]").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedIso = btn.getAttribute("data-cal-date");
          const [y, m] = selectedIso.split("-").map(Number);
          viewYear = y;
          viewMonth = m - 1;
          render();
          renderDayDetail(selectedIso);
          if (selectableMode === "picker") {
            root.dispatchEvent(
              new CustomEvent("advisio:date-selected", {
                detail: { date: selectedIso },
                bubbles: true,
              })
            );
          }
        });
      });
    }

    if (prevBtn) {
      prevBtn.addEventListener("click", () => {
        viewMonth -= 1;
        if (viewMonth < 0) {
          viewMonth = 11;
          viewYear -= 1;
        }
        render();
      });
    }

    if (nextBtn) {
      nextBtn.addEventListener("click", () => {
        viewMonth += 1;
        if (viewMonth > 11) {
          viewMonth = 0;
          viewYear += 1;
        }
        render();
      });
    }

    if (todayBtn && todayIso) {
      todayBtn.addEventListener("click", () => {
        const [y, m] = todayIso.split("-").map(Number);
        viewYear = y;
        viewMonth = m - 1;
        selectedIso = todayIso;
        render();
        renderDayDetail(selectedIso);
      });
    }

    render();
    if (selectedIso) {
      renderDayDetail(selectedIso);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-calendar-widget]").forEach(initCalendar);
  });
})();
