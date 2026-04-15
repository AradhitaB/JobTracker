import { useCallback } from "react";
import { useDropzone } from "react-dropzone";

interface FileDropZoneProps {
  onFile: (file: File) => void;
  loading?: boolean;
}

export function FileDropZone({ onFile, loading }: FileDropZoneProps) {
  const onDrop = useCallback(
    (accepted: File[]) => {
      if (accepted[0]) onFile(accepted[0]);
    },
    [onFile]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "text/csv": [".csv"],
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
      "application/vnd.ms-excel": [".xls"],
    },
    maxFiles: 1,
    disabled: loading,
  });

  return (
    <div
      {...getRootProps()}
      className={[
        "flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-12 text-center transition-colors cursor-pointer",
        isDragActive
          ? "border-indigo-400 bg-indigo-50"
          : "border-gray-300 bg-white hover:border-indigo-300 hover:bg-gray-50",
        loading ? "opacity-50 cursor-not-allowed" : "",
      ].join(" ")}
    >
      <input {...getInputProps()} />
      <div className="text-4xl mb-3">📂</div>
      {isDragActive ? (
        <p className="text-indigo-600 font-medium">Drop the file here…</p>
      ) : (
        <>
          <p className="font-medium text-gray-700">
            {loading ? "Uploading…" : "Drag & drop a file, or click to browse"}
          </p>
          <p className="mt-1 text-sm text-gray-400">CSV or Excel (.csv, .xlsx, .xls) · Max 10 MB</p>
        </>
      )}
    </div>
  );
}
