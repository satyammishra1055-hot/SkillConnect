// Small client-side enhancement: automatically close flash messages after a few seconds.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".alert").forEach((alert) => {
    window.setTimeout(() => {
      if (window.bootstrap) {
        bootstrap.Alert.getOrCreateInstance(alert).close();
      }
    }, 5500);
  });
});
