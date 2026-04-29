import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer,
} from 'recharts';
import { formatSourceLabel, formatIssueLabel } from '../data/socialData';
import styles from './SentimentChart.module.css';

function chipLabel(filterGroup, value) {
  if (value === 'All') return 'All';
  if (filterGroup === 'source') return formatSourceLabel(value);
  if (filterGroup === 'issue') return formatIssueLabel(value);
  if (filterGroup === 'tag') return String(value).replace(/^mr/i, 'MR');
  return value;
}

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const row = payload[0]?.payload;
  const label = row?.fullName || row?.name;
  return (
    <div className={styles.tooltip}>
      <p className={styles.tooltipLabel}>{label}</p>
      <div className={styles.tooltipRow}>
        <span className={styles.tooltipKey}>Posts tagged:</span>
        <span className={styles.tooltipVal}>{payload[0]?.value}</span>
      </div>
    </div>
  );
}

export default function SentimentChart({
  data,
  title = 'Issue categories',
  badge = 'All scraped',
  filterGroup = 'source',
  activeFilter = 'All',
  onFilterChange,
  filterGroups,
  chipCounts,
}) {
  const chips = filterGroups?.[filterGroup] || null;
  const showSourceChips = chips && typeof onFilterChange === 'function';

  const countFor = (key) => {
    if (chipCounts == null || typeof chipCounts !== 'object') return null;
    const c = chipCounts[key];
    return Number.isFinite(c) ? c : null;
  };

  const filterGroupLabel =
    filterGroup === 'tag' ? 'Model' :
    filterGroup === 'issue' ? 'Issue' :
    filterGroup === 'source' ? 'Source' : 'Thread';

  return (
    <div className={styles.card}>
      <div className={styles.cardTitle}>
        {title}
        <span className={styles.badge}>{badge}</span>
      </div>
      {showSourceChips ? (
        <div
          className={styles.filterRow}
          role="group"
          aria-label={`Filter issue categories by ${filterGroupLabel}`}
        >
          {chips.map(f => {
            const n = countFor(f);
            const label = chipLabel(filterGroup, f);
            const a11y = n == null ? label : `${label}, ${n} posts`;
            return (
              <button
                key={f}
                type="button"
                className={`${styles.fchip} ${activeFilter === f ? styles.fchipActive : ''} ${n != null ? styles.fchipStack : ''}`}
                onClick={() => onFilterChange(f)}
                aria-pressed={activeFilter === f}
                aria-label={a11y}
              >
                <span className={styles.fchipLine}>{label}</span>
                {n != null && (
                  <span className={styles.fchipCount} aria-hidden="true">
                    {n}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      ) : null}
      <div className={styles.chartArea}>
        {!data?.length ? (
          <div className={styles.chartEmpty}>No issue stats available.</div>
        ) : (
          <ResponsiveContainer width="100%" height="100%" minHeight={150} minWidth={0}>
            <BarChart data={data} margin={{ top: 2, right: 8, left: -10, bottom: 24 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#d8dee8" vertical={false} />
              <XAxis
                dataKey="name"
                tick={{ fill: '#5c6b80', fontSize: 9 }}
                axisLine={false}
                tickLine={false}
                interval={0}
                angle={-28}
                textAnchor="end"
                height={40}
              />
              <YAxis tick={{ fill: '#5c6b80', fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(74, 111, 143, 0.08)' }} />
              <Bar dataKey="count" fill="#4a6f8f" name="Count" radius={[2, 2, 0, 0]} maxBarSize={30} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
