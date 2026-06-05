document.addEventListener("DOMContentLoaded", () => {
    const editCellModal = document.getElementById("editCellModal");
    if (editCellModal) {
        editCellModal.addEventListener("show.bs.modal", (event) => {
            const button = event.relatedTarget;
            const day = button.getAttribute("data-day");
            const period = button.getAttribute("data-period");
            const subjectId = button.getAttribute("data-subject-id");

            document.getElementById("cellDay").value = day;
            document.getElementById("cellPeriod").value = period;
            document.getElementById("cellSubject").value = subjectId;
            document.getElementById("cellLabel").textContent = `${day}, Period ${period}`;
        });
    }

    const editSubjectModal = document.getElementById("editSubjectModal");
    if (editSubjectModal) {
        editSubjectModal.addEventListener("show.bs.modal", (event) => {
            const button = event.relatedTarget;
            document.getElementById("editSubjectId").value = button.getAttribute("data-subject-id");
            document.getElementById("editSubjectName").value = button.getAttribute("data-name");
            document.getElementById("editSubjectCode").value = button.getAttribute("data-code");
            document.getElementById("editSubjectColor").value = button.getAttribute("data-color");
        });
    }

    document.querySelectorAll(".confirm-delete").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!window.confirm("Delete this subject and clear it from the timetable?")) {
                event.preventDefault();
            }
        });
    });
});
