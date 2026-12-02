
document.addEventListener("DOMContentLoaded", function () {
    const status = document.getElementById("scan-status");
    const scanner = new Html5Qrcode("qr-reader");
    status.innerText = "Starting camera...";
    scanner.start(
        { facingMode: "environment" },
        {
            fps: 10,
            qrbox: { width: 250, height: 250 }
        },
        function (decodedText) {
            try {
                const scannedURL = new URL(decodedText);
                const validPath = /^\/scan-attendance\/\d+\/?$/.test(scannedURL.pathname);
                if (scannedURL.origin !== window.location.origin || !validPath) {
                    status.innerText = "Invalid Class+ attendance QR code.";
                    return;
                }
                scanner.stop().then(function () {
                    window.location.href = scannedURL.href;
                });
            } catch (error) {
                status.innerText = "Invalid QR code.";
            }
        },
        function () {}
    ).then(function () {
        status.innerText = "Camera is ready. Scan the classroom QR code.";
    }).catch(function (error) {
        status.innerText = "Camera could not start. Allow camera permission and use HTTPS or localhost.";
        console.error(error);
    });
});

