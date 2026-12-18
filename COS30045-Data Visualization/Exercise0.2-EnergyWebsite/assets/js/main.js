/* ============================================================
   main.js — Shared JavaScript for all pages
   Handles: navigation active state, mobile toggle, FAQ accordion
   ============================================================ */

// ---- Mobile Navigation Toggle ----
function initNavToggle() {
    var toggle = document.querySelector('.nav__toggle');
    var navLinks = document.querySelector('.nav__links');

    if (toggle && navLinks) {
        toggle.addEventListener('click', function () {
            navLinks.classList.toggle('open');
            // Animate hamburger icon
            toggle.classList.toggle('active');
        });

        // Close menu when a link is clicked (mobile)
        var links = navLinks.querySelectorAll('.nav__link');
        for (var i = 0; i < links.length; i++) {
            links[i].addEventListener('click', function () {
                navLinks.classList.remove('open');
                toggle.classList.remove('active');
            });
        }
    }
}

// ---- FAQ Accordion ----
function initFAQ() {
    var faqItems = document.querySelectorAll('.faq__item');

    for (var i = 0; i < faqItems.length; i++) {
        var question = faqItems[i].querySelector('.faq__question');

        if (question) {
            question.addEventListener('click', (function (item) {
                return function () {
                    // Check if this item is already active
                    var isActive = item.classList.contains('faq__item--active');

                    // Close all other items (only-one-open behavior)
                    var allItems = document.querySelectorAll('.faq__item');
                    for (var j = 0; j < allItems.length; j++) {
                        allItems[j].classList.remove('faq__item--active');
                    }

                    // Toggle the clicked item
                    if (!isActive) {
                        item.classList.add('faq__item--active');
                    }
                };
            })(faqItems[i]));
        }
    }
}

// ---- Smooth Scroll for CTA ----
function initSmoothScroll() {
    var ctaLinks = document.querySelectorAll('a[href^="#"]');

    for (var i = 0; i < ctaLinks.length; i++) {
        ctaLinks[i].addEventListener('click', function (e) {
            var targetId = this.getAttribute('href');
            if (targetId && targetId !== '#') {
                var target = document.querySelector(targetId);
                if (target) {
                    e.preventDefault();
                    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
            }
        });
    }
}

// ---- Initialize all shared functionality ----
document.addEventListener('DOMContentLoaded', function () {
    initNavToggle();
    initFAQ();
    initSmoothScroll();
});
