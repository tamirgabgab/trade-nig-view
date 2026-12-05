/** The props of the panel a `Tabs` strip controls (`id` as given to the strip; one panel whose
 *  content follows the tab, or, with `perTab`, `${id}-panel-${tab}` for each tab's own). */
export function tabPanel(id: string, value: string) {
  return {
    role: 'tabpanel',
    id: `${id}-panel`,
    'aria-labelledby': `${id}-tab-${value}`,
  } as const;
}
