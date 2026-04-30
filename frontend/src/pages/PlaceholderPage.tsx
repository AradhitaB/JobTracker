interface Props { title: string; description: string }

export function PlaceholderPage({ title, description }: Props) {
  return (
    <div className="flex flex-col items-center justify-center h-64 text-center gap-3">
      <h2 className="text-xl font-semibold text-gray-700">{title}</h2>
      <p className="text-sm text-gray-400 max-w-xs">{description}</p>
      <span className="text-3xl">🚧</span>
      <p className="text-xs text-gray-400">Coming in a future phase</p>
    </div>
  );
}
