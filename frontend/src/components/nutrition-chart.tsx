import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export default function NutritionChart({ data }: { data: { nutrient: string; grams: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={210}>
      <BarChart data={data} layout="vertical" margin={{ left: 0, right: 10 }}>
        <CartesianGrid horizontal={false} stroke="#dce6de" />
        <XAxis type="number" fontSize={11} allowDecimals />
        <YAxis type="category" dataKey="nutrient" width={84} fontSize={11} />
        <Tooltip formatter={value => [value + ' g', 'Amount']} />
        <Bar dataKey="grams" fill="#196044" radius={[0, 5, 5, 0]} maxBarSize={22} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  )
}
