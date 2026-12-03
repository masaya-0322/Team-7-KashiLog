
document.addEventListener("DOMContentLoaded", () => {

    const modal = document.getElementById("equipmentModal");
    const openModal = document.getElementById("openModal");
    const closeModal = document.getElementById("closeModal");
    const form = document.getElementById("equipmentForm");
    const equipmentList = document.getElementById("equipmentList");
    const search = document.getElementById("equipmentSearch");
    const filter = document.getElementById("statusFilter");

    // 今日の日付
    const today = new Date();
    document.getElementById("today").textContent =
        today.getFullYear() + "年" +
        (today.getMonth() + 1) + "月" +
        today.getDate() + "日";

    // モーダルを開く
    openModal.addEventListener("click", () => {
        modal.classList.add("show");
    });

    // モーダルを閉じる
    closeModal.addEventListener("click", () => {
        modal.classList.remove("show");
    });

    modal.addEventListener("click", (event) => {
        if (event.target === modal) {
            modal.classList.remove("show");
        }
    });

    // ステータスに応じた表示
    function getStatusClass(status) {
        if (status === "利用可能") return "available";
        if (status === "貸出中") return "rental";
        return "maintenance";
    }

    // 機材の追加
    form.addEventListener("submit", (event) => {
        event.preventDefault();

        const id = document.getElementById("newId").value.trim();
        const name = document.getElementById("newName").value.trim();
        const category = document.getElementById("newCategory").value;
        const status = document.getElementById("newStatus").value;

        if (!id || !name) {
            alert("管理番号と機材名を入力してください。");
            return;
        }

        // 管理番号の重複チェック
        const existingIds = [...equipmentList.querySelectorAll("tr td:first-child")]
            .map(cell => cell.textContent);

        if (existingIds.includes(id)) {
            alert("この管理番号はすでに登録されています。");
            return;
        }

        const row = document.createElement("tr");

        const idCell = document.createElement("td");
        idCell.textContent = id;

        const nameCell = document.createElement("td");
        nameCell.className = "equipment-name";
        nameCell.textContent = name;

        const categoryCell = document.createElement("td");
        categoryCell.textContent = category;

        const statusCell = document.createElement("td");
        const statusBadge = document.createElement("span");
        statusBadge.className = "status " + getStatusClass(status);
        statusBadge.textContent = status;
        statusCell.appendChild(statusBadge);

        const actionCell = document.createElement("td");
        const actionButton = document.createElement("button");
        actionButton.className = "action-button";
        actionButton.textContent = "状態変更 ↻";
        actionCell.appendChild(actionButton);

        row.append(idCell, nameCell, categoryCell, statusCell, actionCell);
        equipmentList.appendChild(row);

        form.reset();
        modal.classList.remove("show");

        updateCounts();
        applyFilters();

        alert("機材を登録しました！");
    });

    // 機材の状態変更
    equipmentList.addEventListener("click", (event) => {
        if (!event.target.classList.contains("action-button")) return;

        const row = event.target.closest("tr");
        const badge = row.querySelector(".status");

        if (!badge) return;

        const statuses = ["利用可能", "貸出中", "メンテナンス中"];
        const currentIndex = statuses.indexOf(badge.textContent);
        const nextStatus = statuses[(currentIndex + 1) % statuses.length];

        badge.textContent = nextStatus;
        badge.className = "status " + getStatusClass(nextStatus);

        updateCounts();
    });

    // 検索と絞り込み
    function applyFilters() {
        const keyword = search.value.toLowerCase();
        const selectedStatus = filter.value;

        let visibleCount = 0;

        [...equipmentList.querySelectorAll("tr")].forEach(row => {
            const text = row.textContent.toLowerCase();
            const status = row.querySelector(".status").textContent;

            const matchesKeyword = text.includes(keyword);
            const matchesStatus =
                selectedStatus === "すべて" ||
                status === selectedStatus;

            const visible = matchesKeyword && matchesStatus;

            row.style.display = visible ? "" : "none";

            if (visible) visibleCount++;
        });

        document.getElementById("resultCount").textContent =
            visibleCount + "件の機材を表示中";
    }

    search.addEventListener("input", applyFilters);
    filter.addEventListener("change", applyFilters);

    // 状況カードの数字を更新
    function updateCounts() {
        const rows = [...equipmentList.querySelectorAll("tr")];

        let available = 0;
        let rental = 0;
        let maintenance = 0;

        rows.forEach(row => {
            const status = row.querySelector(".status").textContent;

            if (status === "利用可能") available++;
            if (status === "貸出中") rental++;
            if (status === "メンテナンス中") maintenance++;
        });

        document.getElementById("totalCount").textContent = rows.length;
        document.getElementById("availableCount").textContent = available;
        document.getElementById("rentalCount").textContent = rental;
        document.getElementById("maintenanceCount").textContent = maintenance;
    }

    updateCounts();
    applyFilters();

});
