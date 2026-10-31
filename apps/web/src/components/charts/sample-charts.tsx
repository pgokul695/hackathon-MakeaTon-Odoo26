"use client";

import * as React from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const mrrData = [
  { month: "May", mrr: 18400, netNew: 3200 },
  { month: "Jun", mrr: 22100, netNew: 3700 },
  { month: "Jul", mrr: 26800, netNew: 4700 },
  { month: "Aug", mrr: 31400, netNew: 4600 },
  { month: "Sep", mrr: 38900, netNew: 7500 },
  { month: "Oct", mrr: 45200, netNew: 6300 },
];

const cashflowData = [
  { month: "May", invoiced: 24500, collected: 22000 },
  { month: "Jun", invoiced: 28900, collected: 27100 },
  { month: "Jul", invoiced: 34200, collected: 32500 },
  { month: "Aug", invoiced: 39800, collected: 36400 },
  { month: "Sep", invoiced: 48000, collected: 45200 },
  { month: "Oct", invoiced: 56400, collected: 53100 },
];

const planDistributionData = [
  { name: "Starter Tier", value: 45, color: "var(--chart-1)" },
  { name: "Growth Tier", value: 30, color: "var(--chart-2)" },
  { name: "Enterprise Pro", value: 15, color: "var(--chart-3)" },
  { name: "Custom Billing", value: 10, color: "var(--chart-4)" },
];

const customTooltipStyle = {
  backgroundColor: "var(--surface)",
  borderColor: "var(--border)",
  borderRadius: "6px",
  color: "var(--text)",
  fontSize: "12px",
  boxShadow: "var(--shadow-md)",
  padding: "8px 12px",
};

export function SampleAreaChart() {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart
        data={mrrData}
        margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
      >
        <defs>
          <linearGradient id="areaGradient" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor="var(--chart-1)" stopOpacity={0.4} />
            <stop offset="95%" stopColor="var(--chart-1)" stopOpacity={0.0} />
          </linearGradient>
        </defs>
        <CartesianGrid
          strokeDasharray="3 3"
          stroke="var(--border)"
          vertical={false}
        />
        <XAxis
          dataKey="month"
          stroke="var(--text-muted)"
          fontSize={11}
          tickLine={false}
          axisLine={{ stroke: "var(--border)" }}
        />
        <YAxis
          stroke="var(--text-muted)"
          fontSize={11}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => `₹${v / 1000}k`}
        />
        <Tooltip contentStyle={customTooltipStyle} />
        <Area
          type="monotone"
          dataKey="mrr"
          name="Monthly Recurring"
          stroke="var(--chart-1)"
          strokeWidth={2}
          fillOpacity={1}
          fill="url(#areaGradient)"
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function SampleBarChart() {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart
        data={cashflowData}
        margin={{ top: 10, right: 10, left: -20, bottom: 0 }}
      >
        <CartesianGrid
          strokeDasharray="3 3"
          stroke="var(--border)"
          vertical={false}
        />
        <XAxis
          dataKey="month"
          stroke="var(--text-muted)"
          fontSize={11}
          tickLine={false}
          axisLine={{ stroke: "var(--border)" }}
        />
        <YAxis
          stroke="var(--text-muted)"
          fontSize={11}
          tickLine={false}
          axisLine={false}
          tickFormatter={(v) => `₹${v / 1000}k`}
        />
        <Tooltip contentStyle={customTooltipStyle} />
        <Bar
          dataKey="invoiced"
          name="Invoiced"
          fill="var(--chart-2)"
          radius={[3, 3, 0, 0]}
        />
        <Bar
          dataKey="collected"
          name="Collected"
          fill="var(--chart-3)"
          radius={[3, 3, 0, 0]}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function SampleDonutChart() {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <PieChart>
        <Tooltip contentStyle={customTooltipStyle} />
        <Pie
          data={planDistributionData}
          cx="50%"
          cy="50%"
          innerRadius={55}
          outerRadius={85}
          paddingAngle={3}
          dataKey="value"
          stroke="var(--surface)"
          strokeWidth={2}
        >
          {planDistributionData.map((entry, index) => (
            <Cell key={`cell-${index}`} fill={entry.color} />
          ))}
        </Pie>
      </PieChart>
    </ResponsiveContainer>
  );
}
