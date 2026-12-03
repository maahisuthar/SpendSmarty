// SpendSmart Dashboard Charts & Month Selector

document.addEventListener("DOMContentLoaded", () => {
    const monthPicker = document.getElementById("dashboardMonthPicker");
    if (monthPicker) {
        monthPicker.addEventListener("change", () => {
            const val = monthPicker.value;
            if (val) {
                window.location.href = `/dashboard?month=${encodeURIComponent(val)}`;
            }
        });
    }

    // Quick Add Modal dynamic category filter
    const quickType = document.getElementById("quickTxType");
    const quickCat = document.getElementById("quickTxCategory");
    if (quickType && quickCat) {
        syncCategorySelect(quickType, quickCat);
        quickType.addEventListener("change", () => syncCategorySelect(quickType, quickCat));
    }

    const payloadEl = document.getElementById("dashboardChartsData");
    if (!payloadEl || !window.Chart) return;

    const chartData = JSON.parse(payloadEl.textContent);
    const currencySymbol = payloadEl.getAttribute("data-currency") || "₹";
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const textColor = isDark ? "#94A3B8" : "#64748B";
    const gridColor = isDark ? "rgba(148, 163, 184, 0.12)" : "rgba(15, 23, 42, 0.06)";

    Chart.defaults.font.family = '"Plus Jakarta Sans", "Inter", sans-serif';
    Chart.defaults.color = textColor;

    // 1. Income vs Expenses (Grouped Bar Chart)
    const iveCanvas = document.getElementById("incomeVsExpenseChart");
    if (iveCanvas) {
        const ive = chartData.income_vs_expense;
        new Chart(iveCanvas, {
            type: "bar",
            data: {
                labels: ive.labels,
                datasets: [
                    {
                        label: "Income",
                        data: ive.income,
                        backgroundColor: "#10B981",
                        borderRadius: 6,
                        barPercentage: 0.7,
                        categoryPercentage: 0.65,
                    },
                    {
                        label: "Expenses",
                        data: ive.expenses,
                        backgroundColor: "#F43F5E",
                        borderRadius: 6,
                        barPercentage: 0.7,
                        categoryPercentage: 0.65,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "top",
                        align: "end",
                        labels: { usePointStyle: true, boxWidth: 8 },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatChartCurrency(ctx.raw, currencySymbol)}`,
                        },
                    },
                },
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        beginAtZero: true,
                        grid: { color: gridColor },
                        ticks: {
                            callback: (val) => `${currencySymbol}${Number(val).toLocaleString("en-IN")}`,
                        },
                    },
                },
            },
        });
    }

    // 2. Expense Distribution by Category (Doughnut Chart)
    const catCanvas = document.getElementById("categoryDistributionChart");
    if (catCanvas && chartData.category_distribution.values.length > 0) {
        const cat = chartData.category_distribution;
        new Chart(catCanvas, {
            type: "doughnut",
            data: {
                labels: cat.labels,
                datasets: [
                    {
                        data: cat.values,
                        backgroundColor: cat.colors,
                        borderWidth: 2,
                        borderColor: isDark ? "#111827" : "#FFFFFF",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "66%",
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { usePointStyle: true, boxWidth: 8, padding: 14 },
                    },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.label}: ${formatChartCurrency(ctx.raw, currencySymbol)}`,
                        },
                    },
                },
            },
        });
    }

    // 3. Monthly Spending Trend (Smooth Area Line Chart)
    const trendCanvas = document.getElementById("spendingTrendChart");
    if (trendCanvas) {
        const trend = chartData.spending_trend;
        new Chart(trendCanvas, {
            type: "line",
            data: {
                labels: trend.labels,
                datasets: [
                    {
                        label: "Daily Spend",
                        data: trend.values,
                        borderColor: "#10B981",
                        backgroundColor: "rgba(16, 185, 129, 0.12)",
                        fill: true,
                        tension: 0.35,
                        pointRadius: 2.5,
                        pointHoverRadius: 5,
                        borderWidth: 2.5,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            title: (items) => `Day ${items[0].label}`,
                            label: (ctx) => `Spent: ${formatChartCurrency(ctx.raw, currencySymbol)}`,
                        },
                    },
                },
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        beginAtZero: true,
                        grid: { color: gridColor },
                        ticks: {
                            callback: (val) => `${currencySymbol}${Number(val).toLocaleString("en-IN")}`,
                        },
                    },
                },
            },
        });
    }
});
