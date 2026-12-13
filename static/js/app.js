/**
 * Advisio 2.0 Core UI Controller
 * Theme switcher, collapsible floating sidebar, mobile drawer, animated toasts,
 * accessible modal transitions, and form loading states.
 */
(function () {
  "use strict";

  const THEME_KEY = "advisio_theme";
  const SIDEBAR_KEY = "advisio_sidebar_collapsed";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const toggleBtn = document.getElementById("theme-toggle");
    if (toggleBtn) {
      const nextLabel = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
      toggleBtn.setAttribute("aria-label", nextLabel);
      toggleBtn.setAttribute("title", nextLabel);
      const sunIcon = toggleBtn.querySelector("[data-icon-sun]");
      const moonIcon = toggleBtn.querySelector("[data-icon-moon]");
      if (sunIcon && moonIcon) {
        sunIcon.style.display = theme === "dark" ? "block" : "none";
        moonIcon.style.display = theme === "dark" ? "none" : "block";
      }
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const preferred =
      saved ||
      (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light");
    applyTheme(preferred);

    const toggleBtn = document.getElementById("theme-toggle");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme") || "light";
        const next = current === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);
      });
    }
  }

  function initCollapsibleSidebar() {
    const shell = document.getElementById("app-shell");
    const collapseBtn = document.getElementById("sidebar-collapse-btn");
    if (!shell || !collapseBtn) return;

    function setCollapsed(collapsed) {
      shell.classList.toggle("is-sidebar-collapsed", collapsed);
      collapseBtn.setAttribute("aria-expanded", String(!collapsed));
      collapseBtn.setAttribute(
        "aria-label",
        collapsed ? "Expand sidebar" : "Collapse sidebar"
      );
    }

    if (localStorage.getItem(SIDEBAR_KEY) === "true") {
      setCollapsed(true);
    }

    collapseBtn.addEventListener("click", () => {
      const next = !shell.classList.contains("is-sidebar-collapsed");
      localStorage.setItem(SIDEBAR_KEY, String(next));
      setCollapsed(next);
    });
  }

  function initMobileDrawer() {
    const openBtn = document.getElementById("mobile-menu-btn");
    const sidebar = document.getElementById("app-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    if (!openBtn || !sidebar || !backdrop) return;

    function setOpen(isOpen) {
      sidebar.classList.toggle("is-open", isOpen);
      backdrop.classList.toggle("is-open", isOpen);
      openBtn.setAttribute("aria-expanded", String(isOpen));
    }

    openBtn.addEventListener("click", () => {
      setOpen(!sidebar.classList.contains("is-open"));
    });
    backdrop.addEventListener("click", () => setOpen(false));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && sidebar.classList.contains("is-open")) {
        setOpen(false);
        openBtn.focus();
      }
    });
  }

  function dismissToast(toast) {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(-8px)";
    window.setTimeout(() => toast.remove(), 220);
  }

  function initToasts() {
    const toasts = document.querySelectorAll("[data-toast]");
    toasts.forEach((toast) => {
      const closeBtn = toast.querySelector("[data-toast-close]");
      let timer = window.setTimeout(() => dismissToast(toast), 5200);

      toast.addEventListener("mouseenter", () => window.clearTimeout(timer));
      toast.addEventListener("mouseleave", () => {
        timer = window.setTimeout(() => dismissToast(toast), 2800);
      });

      if (closeBtn) {
        closeBtn.addEventListener("click", () => {
          window.clearTimeout(timer);
          dismissToast(toast);
        });
      }
    });
  }

  function initCancelModal() {
    const modal = document.getElementById("cancel-modal");
    if (!modal) return;

    const form = document.getElementById("cancel-modal-form");
    const summaryEl = document.getElementById("cancel-modal-summary");
    const closeTriggers = modal.querySelectorAll("[data-modal-close]");
    let lastFocused = null;

    function openModal(trigger) {
      lastFocused = trigger;
      const actionUrl = trigger.getAttribute("data-cancel-url");
      const summaryText = trigger.getAttribute("data-cancel-summary");
      if (form && actionUrl) {
        form.setAttribute("action", actionUrl);
      }
      if (summaryEl && summaryText) {
        summaryEl.textContent = summaryText;
      }
      modal.classList.add("is-open");
      const firstBtn = modal.querySelector("button, [href]");
      if (firstBtn) firstBtn.focus();
    }

    function closeModal() {
      modal.classList.remove("is-open");
      if (lastFocused) lastFocused.focus();
    }

    document.addEventListener("click", (event) => {
      const trigger = event.target.closest("[data-open-cancel-modal]");
      if (trigger) {
        event.preventDefault();
        openModal(trigger);
      }
    });

    closeTriggers.forEach((btn) => btn.addEventListener("click", closeModal));
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeModal();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && modal.classList.contains("is-open")) {
        closeModal();
      }
    });
  }

  function initLoadingForms() {
    document.querySelectorAll("form[data-loading-form]").forEach((form) => {
      form.addEventListener("submit", () => {
        const submitBtn = form.querySelector('button[type="submit"]');
        if (!submitBtn || submitBtn.classList.contains("is-loading")) return;
        submitBtn.classList.add("is-loading");
        const label = submitBtn.getAttribute("data-loading-text") || "Processing...";
        submitBtn.innerHTML = `<span class="spinner" aria-hidden="true"></span><span>${label}</span>`;
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initCollapsibleSidebar();
    initMobileDrawer();
    initToasts();
    initCancelModal();
    initLoadingForms();
  });
})();
