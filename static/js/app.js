/* Shared client-side helpers for CSRF, sidebar drawer, and dynamic skill management */

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") : "";
}

document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar toggle
  const toggleBtn = document.getElementById("sidebarToggleBtn");
  const sidebar = document.getElementById("appSidebar");
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => sidebar.classList.toggle("open"));
    document.addEventListener("click", (e) => {
      if (
        sidebar.classList.contains("open") &&
        !sidebar.contains(e.target) &&
        !toggleBtn.contains(e.target)
      ) {
        sidebar.classList.remove("open");
      }
    });
  }

  // Drag-and-drop highlight for resume upload dropzone
  const dropzone = document.getElementById("resumeDropzone");
  const fileInput = document.getElementById("resumeFileInput");
  const fileLabel = document.getElementById("selectedFileName");
  if (dropzone && fileInput) {
    fileInput.addEventListener("change", () => {
      if (fileInput.files && fileInput.files.length > 0 && fileLabel) {
        const f = fileInput.files[0];
        fileLabel.textContent = `${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
      }
    });
    ["dragenter", "dragover"].forEach((ev) =>
      dropzone.addEventListener(ev, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      })
    );
    ["dragleave", "drop"].forEach((ev) =>
      dropzone.addEventListener(ev, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      })
    );
    dropzone.addEventListener("drop", (e) => {
      if (e.dataTransfer && e.dataTransfer.files.length > 0) {
        fileInput.files = e.dataTransfer.files;
        if (fileLabel) {
          const f = e.dataTransfer.files[0];
          fileLabel.textContent = `${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
        }
      }
    });
  }

  // Dynamic searchable skill input on /skills/select
  const skillInput = document.getElementById("manualSkillInput");
  const suggestionsBox = document.getElementById("skillSuggestions");
  const addForm = document.getElementById("addSkillForm");
  const feedbackBox = document.getElementById("skillActionFeedback");
  const selectedTableBody = document.getElementById("selectedSkillsBody");

  function showFeedback(message, type = "info") {
    if (!feedbackBox) return;
    feedbackBox.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show py-2 small" role="alert">
      ${message}
      <button type="button" class="btn-close py-2" data-bs-dismiss="alert"></button>
    </div>`;
  }

  if (skillInput && suggestionsBox) {
    let timer = null;
    skillInput.addEventListener("input", () => {
      clearTimeout(timer);
      const q = skillInput.value.trim();
      if (!q) {
        suggestionsBox.classList.add("d-none");
        suggestionsBox.innerHTML = "";
        return;
      }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/skills/search?q=${encodeURIComponent(q)}`);
          if (!res.ok) return;
          const data = await res.json();
          if (!data.skills || data.skills.length === 0) {
            suggestionsBox.innerHTML = `<div class="suggestion-item text-muted">
              <span>Press "Add Skill" to add custom skill <strong>${escapeHtml(q)}</strong></span>
            </div>`;
          } else {
            suggestionsBox.innerHTML = data.skills
              .map(
                (s) =>
                  `<div class="suggestion-item" data-name="${escapeHtml(s.name)}">
                    <span><strong>${escapeHtml(s.name)}</strong> <small class="text-muted ms-1">${escapeHtml(s.category)}</small></span>
                    <span class="badge ${s.question_count > 0 ? "bg-success-subtle text-success" : "bg-secondary-subtle text-secondary"}">
                      ${s.question_count > 0 ? `${s.question_count} Qs` : "Custom"}
                    </span>
                  </div>`
              )
              .join("");
          }
          suggestionsBox.classList.remove("d-none");
        } catch (err) {
          console.error(err);
        }
      }, 180);
    });

    suggestionsBox.addEventListener("click", (e) => {
      const item = e.target.closest(".suggestion-item");
      if (item && item.dataset.name) {
        skillInput.value = item.dataset.name;
        suggestionsBox.classList.add("d-none");
      }
    });

    document.addEventListener("click", (e) => {
      if (!suggestionsBox.contains(e.target) && e.target !== skillInput) {
        suggestionsBox.classList.add("d-none");
      }
    });
  }

  if (addForm && skillInput && selectedTableBody) {
    addForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const raw = skillInput.value.trim();
      if (!raw) {
        showFeedback("Please enter a skill name.", "warning");
        return;
      }
      await addSkillViaApi(raw);
      skillInput.value = "";
      if (suggestionsBox) suggestionsBox.classList.add("d-none");
    });

    document.querySelectorAll(".quick-add-skill").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await addSkillViaApi(btn.dataset.skill);
      });
    });
  }

  async function addSkillViaApi(skillName) {
    try {
      const res = await fetch("/api/skills/add", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCsrfToken(),
        },
        body: JSON.stringify({ skill_name: skillName }),
      });
      const data = await res.json();
      if (!res.ok || !data.success) {
        showFeedback(escapeHtml(data.error || "Unable to add skill."), "danger");
        return;
      }
      showFeedback(escapeHtml(data.message), data.created ? "success" : "info");
      if (data.created) {
        window.location.reload();
      }
    } catch (err) {
      showFeedback("Network error while adding skill.", "danger");
    }
  }
});

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}
