(function (global) {
    "use strict";

    const overrides = global.HAPPYKIDS_CONFIG || {};

    global.HappyKidsConfig = Object.freeze({
        GATEWAY_URL: (overrides.GATEWAY_URL || "http://localhost:8000").replace(/\/+$/, ""),
        SANDBOX_URL: (overrides.SANDBOX_URL || "http://localhost:8090").replace(/\/+$/, ""),
        REQUEST_TIMEOUT_MS: Number(overrides.REQUEST_TIMEOUT_MS) || 8000,
        CART_STORAGE_KEY: "happyKidsCarrito",
        SESSION_STORAGE_KEY: "happyKidsSession"
    });
})(window);