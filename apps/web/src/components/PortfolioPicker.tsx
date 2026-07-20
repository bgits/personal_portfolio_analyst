import { Briefcase, Check, ChevronDown, Sparkles } from "lucide-react";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
} from "react";
import { shortDate } from "../lib/format";
import type { PortfolioRecord } from "../types";

interface PortfolioPickerProps {
  portfolios: PortfolioRecord[];
  selectedId: string;
  onChange: (id: string) => void;
}

function portfolioKind(portfolio: PortfolioRecord): string {
  return portfolio.is_demo ? "Illustrative demo" : "Account data";
}

export function PortfolioPicker({ portfolios, selectedId, onChange }: PortfolioPickerProps) {
  const selectedIndex = portfolios.findIndex((portfolio) => portfolio.id === selectedId);
  const selected = selectedIndex >= 0 ? portfolios[selectedIndex] : undefined;
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(Math.max(selectedIndex, 0));
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listboxRef = useRef<HTMLUListElement>(null);
  const typeaheadRef = useRef("");
  const typeaheadTimerRef = useRef<number | undefined>(undefined);
  const controlId = useId();
  const labelId = `${controlId}-label`;
  const currentId = `${controlId}-current`;
  const listboxId = `${controlId}-listbox`;
  const listboxLabelId = `${controlId}-listbox-label`;

  useEffect(() => {
    setActiveIndex(Math.max(selectedIndex, 0));
  }, [selectedIndex]);

  useEffect(() => {
    if (!open) return;
    const focusFrame = window.requestAnimationFrame(() => listboxRef.current?.focus());

    function closeOnOutsidePointer(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }

    document.addEventListener("pointerdown", closeOnOutsidePointer);
    return () => {
      window.cancelAnimationFrame(focusFrame);
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
    };
  }, [open]);

  useEffect(() => () => {
    if (typeaheadTimerRef.current !== undefined) {
      window.clearTimeout(typeaheadTimerRef.current);
    }
  }, []);

  function openPicker(index = Math.max(selectedIndex, 0)) {
    setActiveIndex(index);
    setOpen(true);
  }

  function closePicker(restoreFocus = false) {
    setOpen(false);
    if (restoreFocus) {
      window.requestAnimationFrame(() => triggerRef.current?.focus());
    }
  }

  function selectPortfolio(index: number) {
    const portfolio = portfolios[index];
    if (!portfolio) return;
    if (portfolio.id !== selectedId) onChange(portfolio.id);
    closePicker(true);
  }

  function moveActive(delta: number) {
    if (portfolios.length === 0) return;
    setActiveIndex((current) => (current + delta + portfolios.length) % portfolios.length);
  }

  function handleTypeahead(key: string) {
    if (typeaheadTimerRef.current !== undefined) {
      window.clearTimeout(typeaheadTimerRef.current);
    }
    typeaheadRef.current += key.toLocaleLowerCase();
    const query = typeaheadRef.current;
    const orderedIndexes = portfolios.map((_, index) => (
      (activeIndex + 1 + index) % portfolios.length
    ));
    const match = orderedIndexes.find((index) => (
      portfolios[index]?.name.toLocaleLowerCase().startsWith(query)
    ));
    if (match !== undefined) setActiveIndex(match);
    typeaheadTimerRef.current = window.setTimeout(() => {
      typeaheadRef.current = "";
      typeaheadTimerRef.current = undefined;
    }, 600);
  }

  function handleTriggerKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      openPicker();
    } else if (event.key === "Home") {
      event.preventDefault();
      openPicker(0);
    } else if (event.key === "End") {
      event.preventDefault();
      openPicker(Math.max(portfolios.length - 1, 0));
    }
  }

  function handleListboxKeyDown(event: KeyboardEvent<HTMLUListElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      moveActive(1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      moveActive(-1);
    } else if (event.key === "Home") {
      event.preventDefault();
      setActiveIndex(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setActiveIndex(Math.max(portfolios.length - 1, 0));
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      selectPortfolio(activeIndex);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closePicker(true);
    } else if (event.key === "Tab") {
      closePicker();
    } else if (event.key.length === 1 && !event.altKey && !event.ctrlKey && !event.metaKey) {
      handleTypeahead(event.key);
    }
  }

  function handleBlur(event: FocusEvent<HTMLDivElement>) {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) closePicker();
  }

  return (
    <div className="portfolio-picker" ref={rootRef} onBlur={handleBlur}>
      <span className="sr-only" id={labelId}>Portfolio</span>
      <button
        className={open ? "portfolio-picker__trigger is-open" : "portfolio-picker__trigger"}
        type="button"
        role="combobox"
        aria-labelledby={`${labelId} ${currentId}`}
        aria-controls={listboxId}
        aria-expanded={open}
        aria-haspopup="listbox"
        disabled={!selected}
        ref={triggerRef}
        onClick={() => (open ? closePicker() : openPicker())}
        onKeyDown={handleTriggerKeyDown}
      >
        <span className="portfolio-picker__trigger-mark" aria-hidden="true">
          {selected?.is_demo ? <Sparkles size={15} /> : <Briefcase size={15} />}
        </span>
        <span className="portfolio-picker__trigger-copy">
          <span className="portfolio-picker__trigger-name" id={currentId}>
            {selected?.name ?? "Choose a portfolio"}
          </span>
          {selected && (
            <span className="portfolio-picker__trigger-meta">
              {portfolioKind(selected)} · {shortDate(selected.snapshot_date)}
            </span>
          )}
        </span>
        <ChevronDown className="portfolio-picker__chevron" size={17} aria-hidden="true" />
      </button>

      {open && selected && (
        <div className="portfolio-picker__popover">
          <div className="portfolio-picker__heading">
            <div>
              <strong id={listboxLabelId}>Switch portfolio</strong>
              <span>{portfolios.length} {portfolios.length === 1 ? "portfolio" : "portfolios"}</span>
            </div>
            <span className="portfolio-picker__current-label">Currently viewing</span>
          </div>
          <ul
            className="portfolio-picker__list"
            id={listboxId}
            role="listbox"
            aria-labelledby={listboxLabelId}
            aria-activedescendant={`${controlId}-option-${activeIndex}`}
            tabIndex={-1}
            ref={listboxRef}
            onKeyDown={handleListboxKeyDown}
          >
            {portfolios.map((portfolio, index) => {
              const PortfolioIcon = portfolio.is_demo ? Sparkles : Briefcase;
              const isSelected = portfolio.id === selectedId;
              const isActive = index === activeIndex;
              return (
                <li
                  className={`portfolio-picker__option${isSelected ? " is-selected" : ""}${isActive ? " is-active" : ""}`}
                  id={`${controlId}-option-${index}`}
                  key={portfolio.id}
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => selectPortfolio(index)}
                  onPointerMove={() => setActiveIndex(index)}
                >
                  <span className="portfolio-picker__option-mark" aria-hidden="true">
                    <PortfolioIcon size={17} />
                  </span>
                  <span className="portfolio-picker__option-copy">
                    <strong>{portfolio.name}</strong>
                    <span>{portfolioKind(portfolio)} · As of {shortDate(portfolio.snapshot_date)}</span>
                  </span>
                  <span className="portfolio-picker__check" aria-hidden="true">
                    {isSelected && <Check size={17} strokeWidth={2.4} />}
                  </span>
                </li>
              );
            })}
          </ul>
          <p className="portfolio-picker__footnote">Selection applies across every analysis view.</p>
        </div>
      )}
    </div>
  );
}
