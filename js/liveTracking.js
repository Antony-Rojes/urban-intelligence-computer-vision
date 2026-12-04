/**
 * Live Tracking Map for Government Command Officers.
 * Renders Leaflet map centered on Coimbatore, Tamil Nadu with
 * 4 active buses (Bus 1, Bus 2, Bus 3, Bus 4) and hardcoded JSON report generation.
 */
(function liveTracking() {
  const COIMBATORE_CENTER = [11.0168, 76.9558];

  // 4 Buses Hardcoded for Coimbatore District
  const BUSES = [
    {
      label: "Bus 1",
      id: "TN-38-N-1234",
      route: "Route 10A · Gandhipuram → Peelamedu",
      lat: 11.0183,
      lng: 76.9725,
      speed: "31 km/h",
      updated: "Just now",
      report: {
        bus_id: "Bus 1 (TN-38-N-1234)",
        city: "Coimbatore",
        location: "Gandhipuram Signal",
        gps_coordinates: "11.0183° N, 76.9725° E",
        camera_status: "Active - 1080p Stream",
        detected_events: [
          { time: "10:14 AM", type: "Pothole Detection", severity: "Moderate", location: "Near Gandhipuram Flyover" },
          { time: "10:22 AM", type: "Vehicle Counting", count: "42 Vehicles/min", density: "Normal" }
        ],
        infrastructure_score: "84/100"
      }
    },
    {
      label: "Bus 2",
      id: "TN-38-N-5678",
      route: "Route 70 · RS Puram → Ukkadam",
      lat: 11.0055,
      lng: 76.9558,
      speed: "22 km/h",
      updated: "2s ago",
      report: {
        bus_id: "Bus 2 (TN-38-N-5678)",
        city: "Coimbatore",
        location: "RS Puram DB Road",
        gps_coordinates: "11.0055° N, 76.9558° E",
        camera_status: "Active - 1080p Stream",
        detected_events: [
          { time: "10:08 AM", type: "Congestion Detection", severity: "High", location: "DB Road Junction" },
          { time: "10:19 AM", type: "Waterlogging Detection", status: "Clear" }
        ],
        infrastructure_score: "91/100"
      }
    },
    {
      label: "Bus 3",
      id: "TN-38-N-9012",
      route: "Route 1C · Singanallur → Town Hall",
      lat: 11.0025,
      lng: 77.0111,
      speed: "28 km/h",
      updated: "5s ago",
      report: {
        bus_id: "Bus 3 (TN-38-N-9012)",
        city: "Coimbatore",
        location: "Singanallur Checkpost",
        gps_coordinates: "11.0025° N, 77.0111° E",
        camera_status: "Active - 1080p Stream",
        detected_events: [
          { time: "09:55 AM", type: "Missing Zebra Crossing Detection", severity: "Low", location: "Singanallur Bus Stand" },
          { time: "10:05 AM", type: "ANPR Detection", plates_scanned: 18 }
        ],
        infrastructure_score: "78/100"
      }
    },
    {
      label: "Bus 4",
      id: "TN-38-N-3456",
      route: "Route 45 · Saibaba Colony → Race Course",
      lat: 11.0298,
      lng: 76.9412,
      speed: "26 km/h",
      updated: "1s ago",
      report: {
        bus_id: "Bus 4 (TN-38-N-3456)",
        city: "Coimbatore",
        location: "Saibaba Colony Junction",
        gps_coordinates: "11.0298° N, 76.9412° E",
        camera_status: "Active - 1080p Stream",
        detected_events: [
          { time: "10:12 AM", type: "Road Condition Monitoring", status: "Good" },
          { time: "10:25 AM", type: "Live Face Recognition", status: "No Match" }
        ],
        infrastructure_score: "95/100"
      }
    }
  ];

  function busIcon(label) {
    return L.divIcon({
      className: "custom-bus-icon",
      html: `
        <div class="bus-marker-container">
          <div class="bus-marker-label">${label}</div>
          <div class="bus-marker-pin"></div>
        </div>
      `,
      iconSize: [60, 40],
      iconAnchor: [30, 40],
      popupAnchor: [0, -35]
    });
  }

  function closeReportModal() {
    const modal = document.getElementById("reportModal");
    if (modal) {
      modal.hidden = true;
    }
  }

  function openReportModal(bus) {
    const modal = document.getElementById("reportModal");
    const title = document.getElementById("modalBusTitle");
    const content = document.getElementById("modalReportContent");

    if (!modal || !content) return;

    title.textContent = `Official Intelligence Report — ${bus.label} (${bus.id})`;
    content.innerHTML = `
      <div style="margin-bottom: 14px; font-size: 13.5px; line-height: 1.5; color: #334155;">
        <strong>Route:</strong> ${bus.route}<br>
        <strong>Current Speed:</strong> ${bus.speed}<br>
        <strong>GPS Coordinates:</strong> ${bus.report.gps_coordinates}
      </div>
      <h4 style="font-size: 12px; text-transform: uppercase; color: #1E3A8A; margin-bottom: 6px; font-weight: 700;">Structured JSON Telemetry Output</h4>
      <pre style="background: #0F172A; color: #F8FAFC; padding: 14px; border-radius: 6px; font-family: monospace; font-size: 12px; max-height: 250px; overflow: auto;">${JSON.stringify(bus.report, null, 2)}</pre>
    `;

    modal.hidden = false;
  }

  function popupContent(bus) {
    const el = document.createElement("div");
    el.innerHTML = `
      <h4 class="bus-popup-title" style="color: #1E3A8A; font-weight: 700; margin-bottom: 6px;">${bus.label} — ${bus.id}</h4>
      <dl class="bus-popup-meta">
        <dt>Route</dt><dd>${bus.route}</dd>
        <dt>Speed</dt><dd>${bus.speed}</dd>
        <dt>Updated</dt><dd>${bus.updated}</dd>
      </dl>
      <button type="button" class="bus-popup-report-btn" id="btnReport_${bus.label.replace(/\s+/g, '')}">Generate JSON Report</button>
    `;
    
    setTimeout(() => {
      const btn = el.querySelector(`#btnReport_${bus.label.replace(/\s+/g, '')}`);
      if (btn) {
        btn.addEventListener("click", () => openReportModal(bus));
      }
    }, 0);

    return el;
  }

  function init() {
    const map = L.map("liveMap", {
      zoomControl: true,
      attributionControl: true,
    }).setView(COIMBATORE_CENTER, 13);

    // Free OpenStreetMap Tiles without "API KEY REQUIRED" watermark
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);

    BUSES.forEach((bus) => {
      const marker = L.marker([bus.lat, bus.lng], { icon: busIcon(bus.label) }).addTo(map);
      marker.bindPopup(popupContent(bus));
    });

    const countEl = document.getElementById("busCount");
    if (countEl) countEl.textContent = BUSES.length;

    // Modal Close Event Listeners
    const closeBtn = document.getElementById("closeModalBtn");
    const modal = document.getElementById("reportModal");

    if (closeBtn) {
      closeBtn.addEventListener("click", closeReportModal);
    }

    if (modal) {
      modal.addEventListener("click", (e) => {
        if (e.target === modal) {
          closeReportModal();
        }
      });
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeReportModal();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();