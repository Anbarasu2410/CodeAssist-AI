"use client";
import { useEffect, useState } from "react";
import { FileCode, Folder, FolderOpen, ChevronRight, ChevronDown, Loader2 } from "lucide-react";
import { listRepoFiles } from "@/lib/api";
import { useStore } from "@/lib/store";
import clsx from "clsx";

interface TreeNode {
  name: string;
  path: string;
  isDir: boolean;
  children: TreeNode[];
}

function buildTree(files: string[]): TreeNode[] {
  const root: TreeNode[] = [];
  const map: Record<string, TreeNode> = {};

  for (const file of files) {
    const parts = file.split("/");
    let current = root;
    let currentPath = "";

    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      currentPath = currentPath ? `${currentPath}/${part}` : part;
      const isLast = i === parts.length - 1;

      if (!map[currentPath]) {
        const node: TreeNode = { name: part, path: currentPath, isDir: !isLast, children: [] };
        map[currentPath] = node;
        current.push(node);
      }
      current = map[currentPath].children;
    }
  }

  return root;
}

function TreeItem({ node, depth = 0 }: { node: TreeNode; depth?: number }) {
  const [open, setOpen] = useState(depth < 1);
  const { selectedFile, setSelectedFile } = useStore();

  if (node.isDir) {
    return (
      <div>
        <button
          onClick={() => setOpen(!open)}
          className="flex items-center gap-1.5 w-full px-2 py-1 hover:bg-slate-800 rounded text-sm text-slate-300 text-left"
          style={{ paddingLeft: `${8 + depth * 12}px` }}
        >
          {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
          {open ? <FolderOpen size={14} className="text-yellow-400" /> : <Folder size={14} className="text-yellow-400" />}
          <span className="truncate">{node.name}</span>
        </button>
        {open && node.children.map((child) => (
          <TreeItem key={child.path} node={child} depth={depth + 1} />
        ))}
      </div>
    );
  }

  return (
    <button
      onClick={() => setSelectedFile(node.path)}
      className={clsx(
        "flex items-center gap-1.5 w-full px-2 py-1 rounded text-sm text-left truncate",
        selectedFile === node.path ? "bg-blue-600/20 text-blue-300" : "hover:bg-slate-800 text-slate-400"
      )}
      style={{ paddingLeft: `${8 + depth * 12}px` }}
    >
      <FileCode size={13} className="flex-shrink-0" />
      <span className="truncate">{node.name}</span>
    </button>
  );
}

export default function FileExplorer() {
  const { activeRepo, files, setFiles } = useStore();
  const [loading, setLoading] = useState(false);
  const [tree, setTree] = useState<TreeNode[]>([]);

  useEffect(() => {
    if (!activeRepo) return;
    setLoading(true);
    listRepoFiles(activeRepo.repo_id)
      .then((res) => {
        setFiles(res.data.files);
        setTree(buildTree(res.data.files));
      })
      .finally(() => setLoading(false));
  }, [activeRepo]);

  if (!activeRepo) {
    return (
      <div className="p-4 text-sm text-slate-500 text-center">
        No repository selected
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 size={20} className="animate-spin text-slate-500" />
      </div>
    );
  }

  return (
    <div className="p-2 overflow-y-auto h-full">
      <p className="text-xs text-slate-500 px-2 py-1 mb-1">{files.length} files</p>
      {tree.map((node) => (
        <TreeItem key={node.path} node={node} />
      ))}
    </div>
  );
}
