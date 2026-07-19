import { defineComponent, h, inject, provide } from 'vue'

export function createTableStubs(rowsKey = 'table-test-rows') {
  return {
    ElTable: defineComponent({
      props: { data: { type: Array, default: () => [] } },
      setup(props, { slots }) {
        provide(rowsKey, props.data)
        return () => h('div', { class: 'el-table' }, slots.default?.())
      }
    }),
    ElTableColumn: defineComponent({
      props: ['label', 'width', 'fixed', 'align'],
      setup(props, { slots }) {
        const rows = inject(rowsKey, [])
        return () => h(
          'div',
          {
            class: 'el-table-column',
            'data-align': props.align,
            'data-label': props.label,
            'data-width': props.width
          },
          rows.flatMap((row) => slots.default?.({ row }) ?? [])
        )
      }
    })
  }
}
