import * as Dialog from '@radix-ui/react-dialog';
import { X } from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';
export function cn(...inputs) { return twMerge(clsx(inputs)); }
export function Button({ className, ...props }) { return <button className={cn('button', className)} {...props}/>; }
export function Modal({ open, onOpenChange, title, children }) { return <Dialog.Root open={open} onOpenChange={onOpenChange}><Dialog.Portal container={typeof document !== 'undefined' ? document.querySelector('.app-shell') ?? undefined : undefined}><Dialog.Overlay className="overlay"/><Dialog.Content className="modal"><Dialog.Title>{title}</Dialog.Title><Dialog.Description className="muted">Manage your Cortex workspace.</Dialog.Description><Dialog.Close className="icon close" aria-label="Close dialog"><X size={18}/></Dialog.Close>{children}</Dialog.Content></Dialog.Portal></Dialog.Root>; }
