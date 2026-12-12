import { Search, Star } from 'lucide-react';
import { useCallback, useState } from 'react';

import { useQueryClient } from '@tanstack/react-query';

import { useIndicatorList, type IndicatorInfo } from '../api/indicators.ts';
import { useTemplates, type Template } from '../api/templates.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { MAX_INSTANCES, useIndicatorStore } from '../store/indicatorStore.ts';
import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { addIndicator } from './indicatorActions.ts';
import { IndicatorPreview } from './IndicatorPreview.tsx';
import styles from './IndicatorsDialog.module.css';
import { categories, searchIndicators, type Section } from './indicatorSearch.ts';
import { SearchDialog } from './SearchDialog.tsx';
import { useMediaQuery } from './useMediaQuery.ts';
import { usePresence } from './usePresence.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { applyTemplate, deleteTemplateWithUndo, itemLabels } from './templateActions.ts';
import { TemplatePreview } from './TemplatePreview.tsx';

const NARROW_PREVIEW = '(max-width: 760px)';
/** The left column's group of saved templates (LP6). */
const TEMPLATES = 'templates';

type Row = IndicatorInfo | Template;
const isTemplate = (row: Row): row is Template => 'problems' in row;

/**
 * The indicator picker (ADR 0076), in three columns: the groups (all, favourites, recently used,
 * the registry's categories), the list (type to filter, arrows to move, Enter to add, F in the
 * list for a favourite) and a preview of the highlighted indicator on the chart. The Templates
 * group (LP6, ADR 0156) lists the saved templates: Replace, Add (Enter), Rename, Delete, and
 * Save as template from the chart's indicators.
 */
export function IndicatorsDialog() {
  const open = useUiStore((s) => s.modal === 'indicators');
  const closeModal = useUiStore((s) => s.closeModal);
  const openLearn = useUiStore((s) => s.openLearn);
  const full = useIndicatorStore((s) => s.instances.length >= MAX_INSTANCES);
  const empty = useIndicatorStore((s) => s.instances.length === 0);
  const openModal = useUiStore((s) => s.openModal);
  const client = useQueryClient();
  const templates = useTemplates();
  const registry = useIndicatorList();
  const favourites = useIndicatorPicks((s) => s.favourites);
  const recent = useIndicatorPicks((s) => s.recent);
  const toggleFavourite = useIndicatorPicks((s) => s.toggleFavourite);
  const [section, setSection] = useState<Section>('all');
  // Every visit starts on All: a group left picked would hide what the user types next.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) setSection('all');
  }
  // Below 760 px the preview has no room (the CSS stacks the groups over the list).
  const narrow = useMediaQuery(NARROW_PREVIEW);
  const specs = registry.data;
  const saved = templates.data;
  const search = useCallback(
    (query: string): { label: string; items: Row[] }[] => {
      if (section === TEMPLATES) {
        const q = query.trim().toLowerCase();
        const items = (saved ?? []).filter(
          (t) =>
            q === '' || t.name.toLowerCase().includes(q) || t.items.some((i) => i.id.includes(q)),
        );
        return [{ label: 'Templates', items }];
      }
      return searchIndicators(specs ?? [], query, section, { favourites, recent }).map((g) => ({
        label: g.label,
        items: g.indicators,
      }));
    },
    [specs, section, favourites, recent, saved],
  );
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  const close = () => {
    closeModal('indicators');
  };
  const known = (ids: readonly string[]) =>
    ids.filter((id) => specs?.some((s) => s.id === id)).length;
  const sections: { id: Section; label: string; count: number }[] = [
    { id: 'all', label: 'All', count: specs?.length ?? 0 },
    { id: 'favourites', label: 'Favourites', count: known(favourites) },
    { id: 'recent', label: 'Recently used', count: known(recent) },
    { id: TEMPLATES, label: 'Templates', count: saved?.length ?? 0 },
    ...categories(specs ?? []),
  ];

  return (
    <SearchDialog
      key={key}
      title="Indicators"
      guide="guide-indicators-and-analysis#the-indicators-dialog"
      icon={<Search size={16} />}
      inputLabel="Search indicators"
      listLabel="Indicators"
      placeholder="e.g. EMA or moving average"
      attrs={attrs}
      classNames={{ option: styles.option, dialog: styles.dialog, body: styles.body }}
      search={search}
      itemKey={(row) => (isTemplate(row) ? `template:${row.name}` : row.id)}
      itemAttrs={(row) => ({ 'aria-disabled': (!isTemplate(row) && full) || undefined })}
      renderItem={(row) => {
        if (isTemplate(row)) {
          return (
            <span className={styles.text}>
              <span className={styles.name}>{row.name}</span>
              <span className={styles.line}>
                {row.problems.length > 0
                  ? `Can't apply: ${row.problems.join('; ')}`
                  : itemLabels(row.items, specs ?? []).join(', ')}
              </span>
            </span>
          );
        }
        const spec = row;
        return (
          <>
            <span
              className={styles.star}
              aria-hidden="true"
              title={favourites.includes(spec.id) ? 'Remove from favourites' : 'Add to favourites'}
              onClick={(event) => {
                event.stopPropagation(); // a click on the star is not a pick
                toggleFavourite(spec.id);
              }}
            >
              <Star
                size={14}
                className={favourites.includes(spec.id) ? styles.starOn : undefined}
              />
            </span>
            <span className={styles.text}>
              <span className={styles.name}>
                {spec.name} <span className={styles.short}>{spec.shortName}</span>
              </span>
              <span className={styles.line}>{spec.description}</span>
            </span>
            {spec.intradayOnly && <Badge className={styles.tag}>Intraday only</Badge>}
          </>
        );
      }}
      onPick={(row) => {
        if (isTemplate(row)) {
          applyTemplate(row, 'add', specs ?? []);
          close();
          return;
        }
        if (full) return;
        addIndicator(row);
        close();
      }}
      onListKey={(pressed, row) => {
        if ((pressed !== 'f' && pressed !== 'F') || isTemplate(row)) return false;
        toggleFavourite(row.id);
        return true;
      }}
      footer={
        section === TEMPLATES
          ? (row) => {
              const template = row !== undefined && isTemplate(row) ? row : undefined;
              const apply = (mode: 'replace' | 'add') => {
                if (template === undefined) return;
                applyTemplate(template, mode, specs ?? []);
                close();
              };
              const blocked = template === undefined || template.problems.length > 0;
              return (
                <div className={styles.templateActions}>
                  <Button
                    disabled={empty}
                    title={empty ? 'Add indicators to the chart first' : undefined}
                    onClick={() => {
                      openModal('templateSave');
                    }}
                  >
                    Save as template…
                  </Button>
                  <span className={styles.spacer} />
                  <Button
                    disabled={blocked}
                    onClick={() => {
                      apply('replace');
                    }}
                  >
                    Replace
                  </Button>
                  <Button
                    disabled={blocked}
                    onClick={() => {
                      apply('add');
                    }}
                  >
                    Add
                  </Button>
                  <Button
                    disabled={template === undefined}
                    onClick={() => {
                      if (template !== undefined) openModal('templateRename', template.name);
                    }}
                  >
                    Rename…
                  </Button>
                  <Button
                    disabled={template === undefined}
                    onClick={() => {
                      if (template !== undefined) deleteTemplateWithUndo(client, template);
                    }}
                  >
                    Delete
                  </Button>
                </div>
              );
            }
          : undefined
      }
      onClose={close}
      nav={
        <nav className={styles.nav} aria-label="Indicator groups">
          {sections.map((s) => (
            <button
              key={s.id}
              type="button"
              className={styles.section}
              aria-pressed={section === s.id}
              onClick={() => {
                setSection(s.id);
              }}
            >
              <span>{s.label}</span>
              <span className={styles.count}>{s.count}</span>
            </button>
          ))}
        </nav>
      }
      preview={
        narrow
          ? undefined
          : (spec) =>
              spec === undefined ? (
                <div className={styles.preview} />
              ) : isTemplate(spec) ? (
                <TemplatePreview template={spec} specs={specs ?? []} />
              ) : (
                <IndicatorPreview
                  spec={spec}
                  full={full}
                  onAdd={() => {
                    addIndicator(spec);
                    close();
                  }}
                  onLearn={() => {
                    openLearn(`${PAGE_PREFIX}${spec.learnSlug}`);
                    close();
                  }}
                />
              )
      }
      notice={
        full &&
        section !== TEMPLATES && (
          <p className={styles.notice} role="status">
            The chart has {MAX_INSTANCES} indicators, the maximum. Remove one to add another.
          </p>
        )
      }
      status={(query, count) => {
        if (registry.isPending) return 'Loading indicators…';
        if (registry.isError)
          return 'Could not load the indicator list. Check that the backend is running.';
        if (count > 0) return null;
        if (query.trim() !== '') {
          const group = sections.find((s) => s.id === section);
          return section === 'all' || group === undefined
            ? `No indicator matches “${query.trim()}”.`
            : `No indicator in ${group.label} matches “${query.trim()}”.`;
        }
        if (section === 'favourites')
          return 'No favourites yet: press F on an indicator in the list, or its star.';
        if (section === 'recent') return 'Nothing added yet: the last six you add show here.';
        if (section === TEMPLATES) {
          if (templates.isError)
            return 'Could not load the templates. Check that the backend is running.';
          return query.trim() === ''
            ? 'No templates yet: put indicators on the chart, then Save as template.'
            : `No template matches “${query.trim()}”.`;
        }
        return null;
      }}
    />
  );
}
