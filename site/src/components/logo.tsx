/** A counting token split like a tally stick. The notches don't line up, so the
 *  gap between the halves steps across it like an S. It lands, then parts once on
 *  load; hovering the link around it makes the halves try to fit. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg className={className ? `logo ${className}` : "logo"} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <g className="logo__disc">
        <path className="logo__upper" d="M4.16 29A28 28 0 0 1 59.84 29H48V16H39V29Z" />
        <path className="logo__lower" d="M59.84 35A28 28 0 0 1 4.16 35H16V48H25V35Z" />
      </g>
    </svg>
  );
}
