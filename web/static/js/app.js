/* ============================================================
 *  Study Summarizer - 클라이언트 스크립트
 *  - 메시지 자동 닫힘
 *  - 파일 선택 시 사이즈 검증 / 파일명 표시
 *  - 폼 중복 제출 방지
 * ============================================================ */

(function () {
    "use strict";

    // 1) 알림 메시지 6초 뒤 페이드아웃
    document.querySelectorAll(".message").forEach(function (el) {
        setTimeout(function () {
            el.style.transition = "opacity .4s";
            el.style.opacity = "0";
            setTimeout(function () { el.remove(); }, 500);
        }, 6000);
    });

    // 2) PDF 업로드 사이즈 클라이언트 사이드 검증
    var MAX_BYTES = 50 * 1024 * 1024; // 50MB
    document.querySelectorAll('input[type="file"][accept*="pdf"]').forEach(function (input) {
        input.addEventListener("change", function () {
            var f = input.files && input.files[0];
            if (!f) return;
            if (f.size > MAX_BYTES) {
                alert("파일이 너무 큽니다. 50MB 이하의 PDF만 업로드할 수 있습니다.");
                input.value = "";
                return;
            }
            // 작은 미리보기: 선택한 파일명을 옆에 표시
            var hint = input.parentNode.querySelector(".file-name-hint");
            if (!hint) {
                hint = document.createElement("p");
                hint.className = "help file-name-hint";
                input.parentNode.appendChild(hint);
            }
            hint.textContent = "선택된 파일: " + f.name +
                " (" + (f.size / 1024 / 1024).toFixed(2) + " MB)";
        });
    });

    // 3) 폼 중복 제출 방지 (업로드 폼은 별도 처리됨)
    document.querySelectorAll("form").forEach(function (form) {
        if (form.id === "upload-form") return; // upload-form은 자체 핸들러 사용
        form.addEventListener("submit", function () {
            var btn = form.querySelector('button[type="submit"]');
            if (btn) {
                // 너무 빠른 액션(삭제 confirm 등)은 잠깐만 잠금
                setTimeout(function () { btn.disabled = true; }, 0);
                setTimeout(function () { btn.disabled = false; }, 4000);
            }
        });
    });
})();
