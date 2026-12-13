
import { MapPin } from "lucide-react";

function HotspotTable({ hotspots = [] }) {
  return (
    <section className="dashboard-panel">
      <div className="panel-heading">
        <MapPin size={18} color="#4779e8" />
        <h3>Top Erosion Hotspots</h3>
      </div>

      {hotspots.length === 0 ? (
        <p className="text-sm text-slate-500">
          No hotspot data available.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs text-slate-500">
                <th className="px-3 py-3">Transect</th>
                <th className="px-3 py-3">Bank</th>
                <th className="px-3 py-3">Max erosion</th>
                <th className="px-3 py-3">Coordinates</th>
              </tr>
            </thead>

            <tbody>
              {hotspots.map((spot) => (
                <tr
                  key={spot.transect_id}
                  className="border-b border-slate-100 last:border-0"
                >
                  <td className="px-3 py-3 font-medium">
                    #{spot.transect_id}
                  </td>

                  <td className="px-3 py-3 text-slate-600">
                    {spot.bank_side}
                  </td>

                  <td className="px-3 py-3 font-semibold text-red-600">
                    {spot.max_erosion_m.toFixed(1)} m
                  </td>

                  <td className="px-3 py-3 text-xs text-slate-500">
                    {spot.lat.toFixed(5)}, {spot.lon.toFixed(5)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default HotspotTable;
