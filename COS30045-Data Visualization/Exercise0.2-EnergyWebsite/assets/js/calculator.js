/* ============================================================
   calculator.js — Interactive Appliance Energy Calculator
   Demonstrates: event handling, DOM reading, calculations,
                 dynamic DOM updates, input validation
   ============================================================ */

// ---- Appliance data with pre-loaded wattages ----
var appliances = [
    { name: 'Select an appliance...', watts: 0 },
    { name: 'LED TV (55")', watts: 80 },
    { name: 'OLED TV (65")', watts: 120 },
    { name: 'LCD TV (42")', watts: 100 },
    { name: 'Plasma TV (50")', watts: 300 },
    { name: 'Refrigerator', watts: 150 },
    { name: 'Washing Machine', watts: 500 },
    { name: 'Microwave Oven', watts: 1000 },
    { name: 'Air Conditioner (Split)', watts: 2000 },
    { name: 'Electric Heater', watts: 2400 },
    { name: 'Desktop Computer', watts: 200 },
    { name: 'Laptop', watts: 50 },
    { name: 'Ceiling Fan', watts: 75 },
    { name: 'Custom (enter watts below)', watts: null }
];

// ---- Populate the appliance dropdown ----
function populateApplianceSelect() {
    var select = document.getElementById('appliance-select');
    if (!select) return;

    // Clear existing options
    select.innerHTML = '';

    for (var i = 0; i < appliances.length; i++) {
        var option = document.createElement('option');
        option.value = i;
        option.textContent = appliances[i].name;
        select.appendChild(option);
    }
}

// ---- Handle appliance selection change ----
function onApplianceChange() {
    var select = document.getElementById('appliance-select');
    var wattsInput = document.getElementById('watts-input');

    if (!select || !wattsInput) return;

    var index = parseInt(select.value, 10);
    var appliance = appliances[index];

    if (appliance && appliance.watts !== null && appliance.watts > 0) {
        // Pre-fill watts and make read-only for known appliances
        wattsInput.value = appliance.watts;
        wattsInput.readOnly = true;
        wattsInput.classList.add('valid');
        wattsInput.classList.remove('invalid');
        hideError('watts-error');
    } else {
        // Allow custom input
        wattsInput.value = '';
        wattsInput.readOnly = false;
        wattsInput.focus();
    }
}

// ---- Update the range slider display value ----
function updateHoursDisplay() {
    var slider = document.getElementById('hours-slider');
    var display = document.getElementById('hours-value');

    if (slider && display) {
        display.textContent = slider.value + 'h';
    }
}

// ---- Input validation ----
function validateInputs() {
    var valid = true;

    // Validate appliance selection
    var select = document.getElementById('appliance-select');
    if (select && parseInt(select.value, 10) === 0) {
        valid = false;
    }

    // Validate watts
    var watts = document.getElementById('watts-input');
    if (watts) {
        var wattsVal = parseFloat(watts.value);
        if (isNaN(wattsVal) || wattsVal <= 0 || wattsVal > 10000) {
            watts.classList.add('invalid');
            watts.classList.remove('valid');
            showError('watts-error', 'Enter a valid wattage (1–10,000W)');
            valid = false;
        } else {
            watts.classList.remove('invalid');
            watts.classList.add('valid');
            hideError('watts-error');
        }
    }

    // Validate electricity price
    var price = document.getElementById('price-input');
    if (price) {
        var priceVal = parseFloat(price.value);
        if (isNaN(priceVal) || priceVal <= 0) {
            price.classList.add('invalid');
            price.classList.remove('valid');
            showError('price-error', 'Enter a valid price (greater than 0)');
            valid = false;
        } else {
            price.classList.remove('invalid');
            price.classList.add('valid');
            hideError('price-error');
        }
    }

    return valid;
}

// ---- Show/hide error messages ----
function showError(id, message) {
    var errorEl = document.getElementById(id);
    if (errorEl) {
        errorEl.textContent = message;
        errorEl.classList.add('show');
    }
}

function hideError(id) {
    var errorEl = document.getElementById(id);
    if (errorEl) {
        errorEl.textContent = '';
        errorEl.classList.remove('show');
    }
}

// ---- Perform energy calculations ----
function calculateEnergy() {
    // Validate first
    if (!validateInputs()) return;

    // Read values from DOM
    var watts = parseFloat(document.getElementById('watts-input').value);
    var hours = parseFloat(document.getElementById('hours-slider').value);
    var priceCentsPerKWh = parseFloat(document.getElementById('price-input').value);

    // Calculate energy consumption
    var dailyKWh = (watts * hours) / 1000;
    var monthlyKWh = dailyKWh * 30;
    var yearlyKWh = dailyKWh * 365;

    // Calculate costs (convert cents to dollars)
    var pricePerKWh = priceCentsPerKWh / 100;
    var monthlyCost = monthlyKWh * pricePerKWh;
    var yearlyCost = yearlyKWh * pricePerKWh;

    // Update the results panel
    updateResults(dailyKWh, monthlyKWh, yearlyKWh, monthlyCost, yearlyCost);
}

// ---- Update DOM with calculation results ----
function updateResults(daily, monthly, yearly, monthlyCost, yearlyCost) {
    // Hide placeholder, show results
    var placeholder = document.getElementById('results-placeholder');
    var results = document.getElementById('results-active');

    if (placeholder) placeholder.style.display = 'none';
    if (results) {
        results.classList.add('show');
        results.style.display = 'block';
    }

    // Update stat cards
    var dailyEl = document.getElementById('stat-daily');
    var monthlyEl = document.getElementById('stat-monthly');
    var yearlyEl = document.getElementById('stat-yearly');

    if (dailyEl) dailyEl.textContent = daily.toFixed(2);
    if (monthlyEl) monthlyEl.textContent = monthly.toFixed(1);
    if (yearlyEl) yearlyEl.textContent = yearly.toFixed(0);

    // Update cost display
    var monthlyCostEl = document.getElementById('cost-monthly');
    var yearlyCostEl = document.getElementById('cost-yearly');

    if (monthlyCostEl) monthlyCostEl.textContent = '$' + monthlyCost.toFixed(2);
    if (yearlyCostEl) yearlyCostEl.textContent = '$' + yearlyCost.toFixed(2);

    // Update the bar chart
    updateBarChart(daily, monthly / 30, yearly / 365);
}

// ---- Update the simple visual bar chart ----
function updateBarChart(daily, monthlyAvgDaily, yearlyAvgDaily) {
    // We'll show actual daily, monthly total, yearly total for visual impact
    var dailyKWh = daily;
    var monthlyKWh = daily * 30;
    var yearlyKWh = daily * 365;

    // Find max for scaling
    var max = yearlyKWh;
    var maxBarHeight = 100; // pixels

    var barDaily = document.getElementById('bar-daily');
    var barMonthly = document.getElementById('bar-monthly');
    var barYearly = document.getElementById('bar-yearly');

    if (barDaily) {
        barDaily.style.height = Math.max(4, (dailyKWh / max) * maxBarHeight) + 'px';
    }
    if (barMonthly) {
        barMonthly.style.height = Math.max(4, (monthlyKWh / max) * maxBarHeight) + 'px';
    }
    if (barYearly) {
        barYearly.style.height = maxBarHeight + 'px';
    }
}

// ---- Initialize calculator ----
function initCalculator() {
    populateApplianceSelect();

    // Event listeners
    var select = document.getElementById('appliance-select');
    if (select) {
        select.addEventListener('change', onApplianceChange);
    }

    var slider = document.getElementById('hours-slider');
    if (slider) {
        slider.addEventListener('input', updateHoursDisplay);
        // Set initial display
        updateHoursDisplay();
    }

    // Calculate button
    var calcBtn = document.getElementById('btn-calculate');
    if (calcBtn) {
        calcBtn.addEventListener('click', function (e) {
            e.preventDefault();
            calculateEnergy();
        });
    }

    // Live calculation on input change (optional enhancement)
    var wattsInput = document.getElementById('watts-input');
    var priceInput = document.getElementById('price-input');

    if (wattsInput) {
        wattsInput.addEventListener('input', function () {
            // Auto-calculate if all fields are valid
            if (validateInputs()) {
                calculateEnergy();
            }
        });
    }

    if (priceInput) {
        priceInput.addEventListener('input', function () {
            if (validateInputs()) {
                calculateEnergy();
            }
        });
    }

    if (slider) {
        slider.addEventListener('input', function () {
            updateHoursDisplay();
            if (validateInputs()) {
                calculateEnergy();
            }
        });
    }
}

// ---- Run on DOM ready ----
document.addEventListener('DOMContentLoaded', function () {
    initCalculator();
});
