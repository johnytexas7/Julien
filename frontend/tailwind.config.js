export default {
    content: ["./index.html", "./src/**/*.{ts,tsx}"],
    theme: {
        extend: {
            colors: {
                ink: {
                    950: "#181817",
                    900: "#1d1d1b",
                    850: "#24231f",
                    800: "#2d2c28",
                    700: "#3a3832",
                },
                linen: "#f0ede4",
                muted: "#a9a49a",
                copper: "#d98555",
                sage: "#9ab6a2",
                steel: "#9aa7b5",
            },
            fontFamily: {
                display: ["Georgia", "Cambria", "Times New Roman", "serif"],
                sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
            },
            boxShadow: {
                soft: "0 18px 70px rgba(0, 0, 0, 0.24)",
            },
        },
    },
    plugins: [],
};
