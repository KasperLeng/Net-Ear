import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { keywordData as defaultKeywordData } from '../data/mockData';
import styles from './KeywordPie.module.css';

function CustomTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0];
  return (
    <div className={styles.tooltip}>
      <span style={{ color: d.payload.color, fontWeight: 700 }}>{d.name}</span>
      <span className={styles.tooltipCount}>{d.value} posts</span>
    </div>
  );
}

export default function KeywordPie({ data }) {
  const chartData = data?.length ? data : defaultKeywordData;

  return (
    <div className={styles.card}>
      <div className={styles.cardTitle}>Top issues</div>
      <div className={styles.chartArea}>
        <ResponsiveContainer width="100%" height="100%" minHeight={150} minWidth={0}>
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="48%"
              innerRadius={36}
              outerRadius={58}
              paddingAngle={3}
              dataKey="value"
            >
              {chartData.map((entry, i) => (
                <Cell key={i} fill={entry.color} stroke="transparent" />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
            <Legend
              formatter={v => <span style={{ color: '#5c6b80', fontSize: 9 }}>{v}</span>}
              iconSize={7}
              wrapperStyle={{ fontSize: 9, lineHeight: 1.2, paddingTop: 4 }}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
