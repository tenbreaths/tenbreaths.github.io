// Ten Breaths Studio — Shared Interactive Scripts
(function () {
  'use strict';

  // Mobile navigation toggle
  const navToggle = document.getElementById('navToggle');
  const navLinks = document.getElementById('navLinks');

  if (navToggle && navLinks) {
    const closeMenu = function () {
      navLinks.classList.remove('open');
      navToggle.setAttribute('aria-expanded', 'false');
    };

    navToggle.addEventListener('click', function (e) {
      e.stopPropagation();
      const isOpen = navLinks.classList.toggle('open');
      navToggle.setAttribute('aria-expanded', String(isOpen));
    });

    navLinks.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', closeMenu);
    });

    document.addEventListener('click', function (e) {
      if (!navLinks.contains(e.target) && !navToggle.contains(e.target)) {
        closeMenu();
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeMenu();
    });
  }

  // Gentle scroll-reveal fade-ins (gracefully skipped if none exist on the page)
  const revealEls = document.querySelectorAll('.reveal');
  if (revealEls.length > 0 && 'IntersectionObserver' in window) {
    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('visible');
          }
        });
      },
      { threshold: 0.12 }
    );

    revealEls.forEach(function (el) {
      observer.observe(el);
    });
  } else {
    revealEls.forEach(function (el) {
      el.classList.add('visible');
    });
  }

  // Arrival Guide: click-to-reveal street address & map links
  const addressBtn = document.getElementById('revealAddressBtn');
  const addressPanel = document.getElementById('revealedAddress');
  const addressEl = document.getElementById('addressText');
  const appleLink = document.getElementById('appleMapsLink');
  const googleLink = document.getElementById('googleMapsLink');

  if (addressBtn && addressPanel && addressEl && appleLink && googleLink) {
    addressBtn.addEventListener('click', function () {
      const parts = ['200 Timber', 'View Court', 'Frederick', 'MD'];
      const fullAddress = parts[0] + ' ' + parts[1] + ', ' + parts[2] + ', ' + parts[3];
      const encoded = encodeURIComponent(fullAddress);

      addressEl.textContent = fullAddress;
      appleLink.href = 'https://maps.apple.com/?q=' + encoded;
      googleLink.href = 'https://www.google.com/maps/search/?api=1&query=' + encoded;

      addressPanel.hidden = false;
      addressBtn.setAttribute('aria-expanded', 'true');
      addressBtn.textContent = 'Street address shown below';
      addressBtn.disabled = true;
    });
  }
})();
