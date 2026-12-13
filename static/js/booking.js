/**
 * Advisio 2.0 Calendly-Inspired Booking Experience
 * - Highlights dates containing open slots and disables past/unavailable dates
 * - Displays only slots for the selected date and advisor
 * - Syncs 4-step progress indicator, live summary card, and 5-250 char counter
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

  document.addEventListener("DOMContentLoaded", () => {
    const dataEl = document.getElementById("available-slots-data");
    if (!dataEl) return;

    let allSlots = [];
    try {
      allSlots = JSON.parse(dataEl.textContent || "[]");
    } catch (_err) {
      allSlots = [];
    }

    const advisorSelect = document.getElementById("advisor_id");
    const advisorPills = document.querySelectorAll("[data-advisor-pill]");
    const dateSelect = document.getElementById("slot_date_filter");
    const initialDateInput = document.getElementById("initial_selected_date");
    const hiddenSlotInput = document.getElementById("slot_id");
    const slotListEl = document.getElementById("slot-picker-grid");
    const slotEmptyEl = document.getElementById("slot-picker-empty");
    const totalOpenBadge = document.getElementById("total-open-badge");

    const calMonthEl = document.getElementById("booking-cal-month");
    const calWeekdaysEl = document.getElementById("booking-cal-weekdays");
    const calDaysEl = document.getElementById("booking-cal-days");
    const calPrevBtn = document.getElementById("booking-cal-prev");
    const calNextBtn = document.getElementById("booking-cal-next");

    const reasonInput = document.getElementById("meeting_reason");
    const counterText = document.getElementById("reason-counter-text");
    const counterWrap = document.getElementById("reason-counter-wrap");

    const reviewAdvisor = document.getElementById("review-advisor");
    const reviewDate = document.getElementById("review-date");
    const reviewTime = document.getElementById("review-time");
    const reviewReason = document.getElementById("review-reason");
    const stepEls = document.querySelectorAll("[data-step]");

    if (calWeekdaysEl) {
      calWeekdaysEl.innerHTML = WEEKDAYS.map(
        (day) => `<div class="calendar-weekday">${day}</div>`
      ).join("");
    }

    // Populate advisor open slot counts on quick filter pills
    document.querySelectorAll("[data-adv-count]").forEach((el) => {
      const advId = el.getAttribute("data-adv-count");
      const count = advId
        ? allSlots.filter((s) => String(s.advisor_id) === String(advId)).length
        : allSlots.length;
      el.textContent = `${count} open`;
    });

    // Resolve initial date from preselected slot_id, query date, or first open slot
    let selectedDate = initialDateInput ? initialDateInput.value.trim() : "";
    if (hiddenSlotInput && hiddenSlotInput.value) {
      const preSlot = allSlots.find(
        (s) => String(s.slot_id) === String(hiddenSlotInput.value)
      );
      if (preSlot) {
        selectedDate = preSlot.date_iso;
        if (advisorSelect && !advisorSelect.value) {
          advisorSelect.value = String(preSlot.advisor_id);
        }
      }
    }

    function getAdvisorFilteredSlots() {
      const advVal = advisorSelect ? advisorSelect.value : "";
      return allSlots.filter(
        (s) => !advVal || String(s.advisor_id) === String(advVal)
      );
    }

    function ensureValidSelectedDate() {
      const filtered = getAdvisorFilteredSlots();
      const validDates = new Set(filtered.map((s) => s.date_iso));
      if (!selectedDate || !validDates.has(selectedDate)) {
        selectedDate = filtered.length > 0 ? filtered[0].date_iso : "";
      }
    }

    ensureValidSelectedDate();

    const anchorParts = (
      selectedDate ||
      (allSlots[0] ? allSlots[0].date_iso : "2026-12-12")
    )
      .split("-")
      .map(Number);
    let viewYear = anchorParts[0] || 2026;
    let viewMonth = (anchorParts[1] || 1) - 1;

    function updateStepper() {
      const hasSlot = Boolean(hiddenSlotInput && hiddenSlotInput.value);
      const reasonLen = reasonInput ? reasonInput.value.trim().length : 0;
      const hasValidReason = reasonLen >= 5 && reasonLen <= 250;

      stepEls.forEach((step) => {
        const num = Number(step.getAttribute("data-step"));
        step.classList.remove("is-active", "is-done");
        if (num === 1) {
          step.classList.add("is-done");
        } else if (num === 2) {
          step.classList.add(hasSlot ? "is-done" : "is-active");
        } else if (num === 3) {
          if (hasValidReason && hasSlot) step.classList.add("is-done");
          else if (hasSlot) step.classList.add("is-active");
        } else if (num === 4) {
          if (hasSlot && hasValidReason) step.classList.add("is-active");
        }
      });
    }

    function updateReview(slot) {
      if (slot) {
        if (reviewAdvisor) reviewAdvisor.textContent = slot.advisor_name;
        if (reviewDate) reviewDate.textContent = slot.date_display;
        if (reviewTime) {
          reviewTime.textContent = `${slot.start_time_display} – ${slot.end_time_display}`;
        }
      } else {
        if (reviewAdvisor) reviewAdvisor.textContent = "Select a time slot";
        if (reviewDate) reviewDate.textContent = "—";
        if (reviewTime) reviewTime.textContent = "—";
      }
      updateStepper();
    }

    function syncReasonCounter() {
      if (!reasonInput || !counterText || !counterWrap) return;
      const trimmedLen = reasonInput.value.trim().length;
      counterText.textContent = `${trimmedLen} / 250 characters`;
      counterWrap.classList.toggle("is-valid", trimmedLen >= 5 && trimmedLen <= 250);
      counterWrap.classList.toggle("is-invalid", trimmedLen > 250);
      if (reviewReason) {
        reviewReason.textContent =
          trimmedLen > 0
            ? reasonInput.value.trim()
            : "Enter your advising topic (5–250 characters)";
      }
      updateStepper();
    }

    function syncAdvisorPills() {
      const currentAdv = advisorSelect ? advisorSelect.value : "";
      advisorPills.forEach((pill) => {
        const isMatch = pill.getAttribute("data-advisor-pill") === currentAdv;
        pill.classList.toggle("is-selected", isMatch);
        pill.setAttribute("aria-pressed", isMatch ? "true" : "false");
      });

      const count = getAdvisorFilteredSlots().length;
      if (totalOpenBadge) {
        totalOpenBadge.textContent = `${count} open ${count === 1 ? "slot" : "slots"}`;
      }
    }

    function populateDateDropdown() {
      if (!dateSelect) return;
      const filtered = getAdvisorFilteredSlots();
      const dateMap = new Map();
      filtered.forEach((s) => {
        if (!dateMap.has(s.date_iso)) {
          dateMap.set(s.date_iso, s.date_display);
        }
      });

      dateSelect.innerHTML = "";
      if (dateMap.size === 0) {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "No open dates available";
        dateSelect.appendChild(opt);
        return;
      }

      dateMap.forEach((display, iso) => {
        const opt = document.createElement("option");
        opt.value = iso;
        opt.textContent = display;
        dateSelect.appendChild(opt);
      });

      if (selectedDate && dateMap.has(selectedDate)) {
        dateSelect.value = selectedDate;
      }
    }

    function renderBookingCalendar() {
      if (!calDaysEl || !calMonthEl) return;
      calMonthEl.textContent = `${MONTHS[viewMonth]} ${viewYear}`;

      const filtered = getAdvisorFilteredSlots();
      const countByDate = new Map();
      filtered.forEach((s) => {
        countByDate.set(s.date_iso, (countByDate.get(s.date_iso) || 0) + 1);
      });

      const firstWeekday = new Date(viewYear, viewMonth, 1).getDay();
      const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
      const daysInPrevMonth = new Date(viewYear, viewMonth, 0).getDate();

      const cells = [];
      for (let i = firstWeekday - 1; i >= 0; i -= 1) {
        const d = daysInPrevMonth - i;
        const pm = viewMonth === 0 ? 11 : viewMonth - 1;
        const py = viewMonth === 0 ? viewYear - 1 : viewYear;
        cells.push({ iso: toIsoDate(py, pm, d), day: d, outside: true });
      }
      for (let d = 1; d <= daysInMonth; d += 1) {
        cells.push({ iso: toIsoDate(viewYear, viewMonth, d), day: d, outside: false });
      }
      const trailing = (7 - (cells.length % 7)) % 7;
      for (let t = 1; t <= trailing; t += 1) {
        const nm = viewMonth === 11 ? 0 : viewMonth + 1;
        const ny = viewMonth === 11 ? viewYear + 1 : viewYear;
        cells.push({ iso: toIsoDate(ny, nm, t), day: t, outside: true });
      }

      calDaysEl.innerHTML = cells
        .map((cell) => {
          const openCount = countByDate.get(cell.iso) || 0;
          const isAvailable = openCount > 0;
          const isSelected = cell.iso === selectedDate;
          const classes = ["calendar-day"];
          if (cell.outside) classes.push("is-outside");
          if (isAvailable) classes.push("is-available");
          else classes.push("is-disabled");
          if (isSelected) classes.push("is-selected");

          return `
            <button
              type="button"
              class="${classes.join(" ")}"
              data-book-date="${cell.iso}"
              ${isAvailable ? "" : "disabled aria-disabled=\"true\""}
              aria-label="${cell.iso}${isAvailable ? `, ${openCount} open slots` : ", unavailable"}"
              aria-pressed="${isSelected ? "true" : "false"}"
            >
              <span class="tabular">${cell.day}</span>
              ${
                isAvailable
                  ? '<span class="calendar-dots" aria-hidden="true"><span class="cal-dot cal-dot--available"></span></span>'
                  : '<span class="calendar-dots" aria-hidden="true"></span>'
              }
            </button>
          `;
        })
        .join("");

      calDaysEl.querySelectorAll("[data-book-date]:not(:disabled)").forEach((btn) => {
        btn.addEventListener("click", () => {
          selectedDate = btn.getAttribute("data-book-date");
          const [y, m] = selectedDate.split("-").map(Number);
          viewYear = y;
          viewMonth = m - 1;
          if (dateSelect) dateSelect.value = selectedDate;
          renderBookingCalendar();
          renderTimeSlots();
        });
      });
    }

    function renderTimeSlots() {
      if (!slotListEl || !hiddenSlotInput) return;
      const filtered = getAdvisorFilteredSlots().filter(
        (s) => selectedDate && s.date_iso === selectedDate
      );
      const currentSlotId = hiddenSlotInput.value;

      slotListEl.innerHTML = "";
      if (filtered.length === 0) {
        if (slotEmptyEl) slotEmptyEl.style.display = "flex";
        hiddenSlotInput.value = "";
        updateReview(null);
        return;
      }

      if (slotEmptyEl) slotEmptyEl.style.display = "none";
      let matchedSlot = null;

      filtered.forEach((slot) => {
        const isSelected = String(slot.slot_id) === String(currentSlotId);
        if (isSelected) matchedSlot = slot;

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `time-btn${isSelected ? " is-selected" : ""}`;
        btn.setAttribute("data-slot-id", String(slot.slot_id));
        btn.setAttribute("aria-pressed", isSelected ? "true" : "false");
        btn.innerHTML = `
          <span class="time-btn__window tabular">${slot.start_time_display} – ${slot.end_time_display}</span>
          <span class="time-btn__advisor">${slot.advisor_name}</span>
        `;
        btn.addEventListener("click", () => {
          hiddenSlotInput.value = String(slot.slot_id);
          renderTimeSlots();
        });
        slotListEl.appendChild(btn);
      });

      if (!matchedSlot) {
        hiddenSlotInput.value = "";
      }
      updateReview(matchedSlot);
    }

    function handleAdvisorChanged() {
      syncAdvisorPills();
      ensureValidSelectedDate();
      if (selectedDate) {
        const [y, m] = selectedDate.split("-").map(Number);
        viewYear = y;
        viewMonth = m - 1;
      }
      populateDateDropdown();
      renderBookingCalendar();
      renderTimeSlots();
    }

    if (advisorSelect) {
      advisorSelect.addEventListener("change", handleAdvisorChanged);
    }

    advisorPills.forEach((pill) => {
      pill.addEventListener("click", () => {
        if (advisorSelect) {
          advisorSelect.value = pill.getAttribute("data-advisor-pill") || "";
          handleAdvisorChanged();
        }
      });
    });

    if (dateSelect) {
      dateSelect.addEventListener("change", () => {
        selectedDate = dateSelect.value;
        if (selectedDate) {
          const [y, m] = selectedDate.split("-").map(Number);
          viewYear = y;
          viewMonth = m - 1;
        }
        renderBookingCalendar();
        renderTimeSlots();
      });
    }

    if (calPrevBtn) {
      calPrevBtn.addEventListener("click", () => {
        viewMonth -= 1;
        if (viewMonth < 0) {
          viewMonth = 11;
          viewYear -= 1;
        }
        renderBookingCalendar();
      });
    }

    if (calNextBtn) {
      calNextBtn.addEventListener("click", () => {
        viewMonth += 1;
        if (viewMonth > 11) {
          viewMonth = 0;
          viewYear += 1;
        }
        renderBookingCalendar();
      });
    }

    if (reasonInput) {
      reasonInput.addEventListener("input", syncReasonCounter);
      syncReasonCounter();
    }

    syncAdvisorPills();
    populateDateDropdown();
    renderBookingCalendar();
    renderTimeSlots();
  });
})();
