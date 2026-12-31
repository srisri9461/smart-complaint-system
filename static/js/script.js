/* ==========================================================================
   Digital Complaint Management System — Interactive JS
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Toggle password visibility buttons
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isPassword = input.type === "password";
      input.type = isPassword ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) {
        icon.classList.toggle("bi-eye", !isPassword);
        icon.classList.toggle("bi-eye-slash", isPassword);
      }
    });
  });

  // 2. Copy Complaint ID buttons
  document.querySelectorAll("[data-copy-text]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const text = btn.getAttribute("data-copy-text") || "";
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        const origHtml = btn.innerHTML;
        btn.innerHTML = '<i class="bi bi-check2 me-1"></i>Copied';
        btn.classList.add("btn-success");
        btn.classList.remove("btn-outline-secondary", "btn-outline-primary");
        setTimeout(() => {
          btn.innerHTML = origHtml;
          btn.classList.remove("btn-success");
          btn.classList.add("btn-outline-primary");
        }, 1800);
      } catch (_err) {
        // Fallback copy
        const temp = document.createElement("input");
        temp.value = text;
        document.body.appendChild(temp);
        temp.select();
        document.execCommand("copy");
        temp.remove();
      }
    });
  });

  // 3. Auto-dismiss non-critical alerts after 6 seconds
  document.querySelectorAll(".alert.auto-dismiss").forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && bootstrap.Alert) {
        const instance = bootstrap.Alert.getOrCreateInstance(alertEl);
        instance.close();
      }
    }, 6500);
  });

  // 4. Client-side live validation helper for registration / reset password match
  const pwdConfirmForm = document.querySelector("[data-validate-password-match]");
  if (pwdConfirmForm) {
    const pwd = pwdConfirmForm.querySelector('input[name="password"]');
    const confirm = pwdConfirmForm.querySelector('input[name="confirm_password"]');
    const feedback = document.getElementById("passwordMatchFeedback");

    const checkMatch = () => {
      if (!pwd || !confirm || !feedback) return true;
      if (!confirm.value) {
        feedback.textContent = "";
        confirm.classList.remove("is-invalid", "is-valid");
        return true;
      }
      const matches = pwd.value === confirm.value;
      confirm.classList.toggle("is-valid", matches);
      confirm.classList.toggle("is-invalid", !matches);
      feedback.textContent = matches ? "Passwords match." : "Passwords do not match.";
      feedback.className = matches ? "form-text text-success" : "form-text text-danger";
      return matches;
    };

    if (pwd && confirm) {
      pwd.addEventListener("input", checkMatch);
      confirm.addEventListener("input", checkMatch);
      pwdConfirmForm.addEventListener("submit", (e) => {
        if (!checkMatch()) {
          e.preventDefault();
          confirm.focus();
        }
      });
    }
  }

  // 5. Image Upload Dropzone & Preview (complaint_form.html)
  const dropzone = document.getElementById("imageDropzone");
  const fileInput = document.getElementById("complaintImageInput");
  const uploadPromptWrap = document.getElementById("uploadPromptWrap");
  const previewWrap = document.getElementById("imagePreviewWrap");
  const previewImg = document.getElementById("imagePreviewImg");
  const previewMeta = document.getElementById("imagePreviewMeta");
  const clearBtn = document.getElementById("clearImageBtn");
  const imageError = document.getElementById("imageClientError");

  if (dropzone && fileInput) {
    const MAX_BYTES = 5 * 1024 * 1024;
    const ALLOWED_TYPES = ["image/jpeg", "image/jpg", "image/png"];

    const resetPreview = () => {
      fileInput.value = "";
      if (uploadPromptWrap) uploadPromptWrap.classList.remove("d-none");
      if (previewWrap) previewWrap.classList.add("d-none");
      if (previewImg) previewImg.src = "";
      if (previewMeta) previewMeta.textContent = "";
      if (imageError) imageError.classList.add("d-none");
    };

    const handleFile = (file) => {
      if (!file) {
        resetPreview();
        return;
      }
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (!ALLOWED_TYPES.includes(file.type) && !["jpg", "jpeg", "png"].includes(ext)) {
        resetPreview();
        if (imageError) {
          imageError.textContent = "Invalid file type. Please upload a JPG, JPEG, or PNG image.";
          imageError.classList.remove("d-none");
        }
        return;
      }
      if (file.size > MAX_BYTES) {
        resetPreview();
        if (imageError) {
          imageError.textContent = "File exceeds the 5 MB maximum upload size.";
          imageError.classList.remove("d-none");
        }
        return;
      }
      if (imageError) imageError.classList.add("d-none");

      const reader = new FileReader();
      reader.onload = (ev) => {
        if (previewImg) previewImg.src = ev.target.result;
        if (previewMeta) {
          const kb = (file.size / 1024).toFixed(1);
          previewMeta.textContent = `${file.name} (${kb} KB)`;
        }
        if (uploadPromptWrap) uploadPromptWrap.classList.add("d-none");
        if (previewWrap) previewWrap.classList.remove("d-none");
      };
      reader.readAsDataURL(file);
    };

    dropzone.addEventListener("click", (e) => {
      if (e.target.closest("#clearImageBtn")) return;
      if (e.target.closest("label[for='complaintImageInput']")) return;
      if (e.target === fileInput) return;
      fileInput.click();
    });

    dropzone.addEventListener("keydown", (e) => {
      if (e.target !== dropzone) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });

    fileInput.addEventListener("change", () => {
      handleFile(fileInput.files[0]);
    });

    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (files && files.length > 0) {
        try {
          const dt = new DataTransfer();
          dt.items.add(files[0]);
          fileInput.files = dt.files;
        } catch (_err) {
          fileInput.files = files;
        }
        handleFile(files[0]);
      }
    });

    if (clearBtn) {
      clearBtn.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        resetPreview();
      });
    }
  }

  // 6. Description live character counter
  const descInput = document.getElementById("complaintDescription");
  const descCounter = document.getElementById("descCharCount");
  if (descInput && descCounter) {
    const updateCount = () => {
      descCounter.textContent = `${descInput.value.length} / 3000`;
    };
    descInput.addEventListener("input", updateCount);
    updateCount();
  }

  // 7. Image Enlargement Lightbox Modal
  const lightboxEl = document.getElementById("imageLightboxModal");
  if (lightboxEl && window.bootstrap) {
    const lightboxImg = document.getElementById("lightboxModalImg");
    const lightboxTitle = document.getElementById("lightboxModalTitle");
    const lightboxModal = bootstrap.Modal.getOrCreateInstance(lightboxEl);

    document.addEventListener("click", (e) => {
      const trigger = e.target.closest("[data-enlarge-src]");
      if (!trigger) return;
      const src = trigger.getAttribute("data-enlarge-src");
      const title = trigger.getAttribute("data-enlarge-title") || "Complaint Photograph";
      if (lightboxImg) lightboxImg.src = src;
      if (lightboxTitle) lightboxTitle.textContent = title;
      lightboxModal.show();
    });
  }

  // 8. Admin Delete Confirmation Modal
  const deleteModalEl = document.getElementById("deleteComplaintModal");
  if (deleteModalEl && window.bootstrap) {
    const deleteForm = document.getElementById("deleteComplaintForm");
    const deleteIdLabel = document.getElementById("deleteComplaintIdLabel");
    const deleteModal = bootstrap.Modal.getOrCreateInstance(deleteModalEl);

    document.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-delete-url]");
      if (!btn) return;
      const actionUrl = btn.getAttribute("data-delete-url");
      const cid = btn.getAttribute("data-complaint-id") || "";
      if (deleteForm) deleteForm.action = actionUrl;
      if (deleteIdLabel) deleteIdLabel.textContent = cid;
      deleteModal.show();
    });
  }

  // 9. Admin Student Table Instant Client-Side Search
  const studentSearch = document.getElementById("studentTableSearch");
  const studentTable = document.getElementById("studentsDataTable");
  if (studentSearch && studentTable) {
    const rows = studentTable.querySelectorAll("tbody tr[data-search-row]");
    studentSearch.addEventListener("input", () => {
      const term = studentSearch.value.trim().toLowerCase();
      rows.forEach((row) => {
        const hay = row.textContent.toLowerCase();
        row.classList.toggle("d-none", term !== "" && !hay.includes(term));
      });
    });
  }

  // 10. Student Dashboard Complaint Table Instant Filter
  const studentComplaintSearch = document.getElementById("studentComplaintSearch");
  const studentComplaintTable = document.getElementById("studentComplaintsTable");
  if (studentComplaintSearch && studentComplaintTable) {
    const rows = studentComplaintTable.querySelectorAll("tbody tr[data-search-row]");
    studentComplaintSearch.addEventListener("input", () => {
      const term = studentComplaintSearch.value.trim().toLowerCase();
      rows.forEach((row) => {
        row.classList.toggle("d-none", term !== "" && !row.textContent.toLowerCase().includes(term));
      });
    });
  }

  // 11. Bootstrap-style form validation fallback
  document.querySelectorAll("form.needs-validation").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!form.checkValidity()) {
        e.preventDefault();
        e.stopPropagation();
      }
      form.classList.add("was-validated");
    });
  });

  // 12. Animated progress bars inside admin overview
  document.querySelectorAll("[data-bar-width]").forEach((bar) => {
    const width = bar.getAttribute("data-bar-width") || "0%";
    requestAnimationFrame(() => {
      bar.style.width = width;
    });
  });
});
