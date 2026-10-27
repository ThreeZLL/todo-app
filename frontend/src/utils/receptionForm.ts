import type { FormSchema, JsonValue } from '@/types/reception'

export function resolveSchema(schema: FormSchema, root: FormSchema): FormSchema {
  if (schema.$ref) return { ...root.$defs?.[schema.$ref.split('/').pop() ?? ''], title: schema.title ?? root.$defs?.[schema.$ref.split('/').pop() ?? '']?.title }
  if (schema.anyOf) return { ...schema, ...resolveSchema(schema.anyOf.find(s => s.type !== 'null') ?? {}, root), title: schema.title }
  return schema
}
export function emptyValue(schema: FormSchema, root: FormSchema): JsonValue {
  if (schema.default !== undefined) return structuredClone(schema.default)
  const resolved = resolveSchema(schema, root)
  if (resolved.type === 'object') return Object.fromEntries(Object.entries(resolved.properties ?? {}).map(([key, field]) => [key, emptyValue(field, root)]))
  if (resolved.type === 'array') return []
  if (resolved.type === 'boolean') return false
  return null
}
export const valueLabels: Record<string, string> = {
  employee: '员工餐（￥15）', unknown: '待确认', yes: '是', no: '否', breakfast: '早餐', lunch: '午餐', dinner: '晚餐',
  meal: '餐费', meal_and_alcohol: '餐费及酒水', guests: '接待对象人数', total: '含陪同的总人数',
  eligible: '符合接待对象范围', prohibited: '明确涉及制度禁止范围', municipal_soe: '市属国企',
  working: '工作餐', banquet: '商务宴请', designated: '内部或定点', other: '其他', none: '未发现',
  protected_suspected: '疑似保护动物相关', luxury_suspected: '疑似名贵高档菜品', poker: '扑克', beverage: '饮料', cigarette: '香烟', white: '白酒', red: '红酒',
  group: '明确不重叠的分桌人数', printed_grid: '印刷表格', printed_list: '印刷清单', handwritten: '纯手写', round: '圆形', oval: '椭圆形', square: '方形',
}
