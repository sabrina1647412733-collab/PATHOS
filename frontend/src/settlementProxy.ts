// A separate visual estimate. Never persist these weights as observations.
export type Settlement = {
  type: 'Feature'; id: string; geometry: {type: 'Point'; coordinates: number[]};
  properties: {name: string; iso2: string; province: string | null; population_weight: number};
};
export function settlementProxy(settlements: Settlement[], reports: Map<string, any>, provincial: boolean) {
  const keyOf = (p: Settlement['properties']) => provincial ? p.province : (p.iso2 === 'TW' && !reports.has('TW') ? 'CN' : p.iso2);
  const eligible = settlements.filter(f => {
    const key = keyOf(f.properties), row = key ? reports.get(key) : null;
    return row && typeof row.value === 'number' && Number.isFinite(row.value) && row.value > 0 &&
      Number.isFinite(f.properties.population_weight) && f.properties.population_weight > 0;
  });
  const totals = new Map<string, number>();
  for (const f of eligible) {
    const key = keyOf(f.properties)!;
    totals.set(key, (totals.get(key) || 0) + f.properties.population_weight);
  }
  return eligible.map(f => {
    const key = keyOf(f.properties)!, report = reports.get(key);
    const estimatedWeight = report.value * f.properties.population_weight / totals.get(key)!;
    return {...f, properties: {...f.properties, report_scope: provincial ? 'province' : 'country',
      report_key: key, regional_report_value: report.value, estimated_weight: estimatedWeight,
      // Log compression keeps tiny/large regions readable; no risk semantics.
      strength: Math.min(1, Math.max(0, Math.log10(1 + estimatedWeight) / 5)),
      location_method: 'Real settlement; population-weighted cartographic estimate, NOT reported city cases',
    }};
  });
}
