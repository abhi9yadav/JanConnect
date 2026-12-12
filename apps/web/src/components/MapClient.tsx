"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

interface MapPoint {
  name: string;
  subtitle: string;
  lat: number;
  lon: number;
}

const PRAYAGRAJ_ANCHORS: MapPoint[] = [
  { name: "Prayagraj District HQ", subtitle: "District Administration", lat: 25.4358, lon: 81.8463 },
  { name: "Karchhana Tehsil", subtitle: "Blocks: Chaka, Karchhana, Kaundhiyara", lat: 25.284, lon: 81.915 },
  { name: "Phulpur Tehsil", subtitle: "Blocks: Bahariya, Phulpur, Bahadurpur, Sahson", lat: 25.551, lon: 82.092 },
  { name: "Soraon Tehsil", subtitle: "Blocks: Kaurihar, Holagarh, Mauaima, Soraon", lat: 25.605, lon: 81.845 },
  { name: "Handia Tehsil", subtitle: "Blocks: Pratappur, Saidabad, Dhanupur, Handia", lat: 25.374, lon: 82.182 },
  { name: "Bara Tehsil", subtitle: "Blocks: Jasra, Shankargarh", lat: 25.252, lon: 81.588 },
  { name: "Meja Tehsil", subtitle: "Blocks: Uruwa, Meja, Manda", lat: 25.134, lon: 82.126 },
  { name: "Koraon Tehsil", subtitle: "Block: Koraon", lat: 24.989, lon: 82.054 },
];

export function MapClient() {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const map = L.map(containerRef.current).setView([25.38, 81.92], 10);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);

    PRAYAGRAJ_ANCHORS.forEach((pt) => {
      L.circleMarker([pt.lat, pt.lon], {
        radius: 8,
        color: "#0f2942",
        fillColor: "#047857",
        fillOpacity: 0.85,
      })
        .addTo(map)
        .bindPopup(`<strong>${pt.name}</strong><br/>${pt.subtitle}`);
    });

    return () => {
      map.remove();
    };
  }, []);

  return <div ref={containerRef} className="h-[460px] w-full rounded-xl border border-slate-200" />;
}
