/** A labelled row of selectable chips: sizes, grinds, colours, plans. */
export default function OptionChips({ label, options, value, onChange, name, hint }) {
  return (
    <fieldset className="option-group">
      <legend>
        {label}
        {hint && <span className="option-hint">{hint}</span>}
      </legend>
      <div className="chips" role="radiogroup" aria-label={label}>
        {options.map((option) => (
          <button
            key={option.value ?? "none"}
            type="button"
            role="radio"
            aria-checked={value === option.value}
            className={value === option.value ? "chip active" : "chip"}
            onClick={() => onChange(option.value)}
            data-testid={`${name}-${option.value ?? "none"}`}
          >
            {option.label}
            {option.extra && <small>{option.extra}</small>}
          </button>
        ))}
      </div>
    </fieldset>
  );
}
