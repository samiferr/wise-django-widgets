document.addEventListener('alpine:init', () => {
    const { requestSuggestions, firstPageUrl, cellValue } = window.wsTableData;

    Alpine.data('wsDatatable', (loadPage = requestSuggestions) => ({
        query: '',
        ordering: '',
        filters: {},
        items: [],
        count: 0,
        nextUrl: null,
        loading: true,
        showLoading: false,
        error: '',
        debounceTimer: null,
        loadingTimer: null,
        request: null,
        cellValue,
        sidebarTitle: '',
        sidebarPageUrl: null,
        sidebarUrl: '',
        sidebarId: null,
        sidebarError: '',
        saveError: '',
        sidebarLoading: false,
        sidebarSaving: false,
        showSidebarLoading: false,
        showSaving: false,
        sidebarTimer: null,
        sidebarRequest: null,
        sidebarVersion: 0,
        sidebarKind: '',
        backdropPressed: false,
        appending: false,
        pendingReload: null,
        reloadFailed: false,
        successMessage: '',
        activeRowId: null,
        toast: '',
        toastTimer: null,

        init() {
            this.ordering = this.$el.dataset.ordering;
            this.refresh();
        },

        destroy() {
            this.cancelPending();
            this.sidebarRequest?.abort();
            clearTimeout(this.toastTimer);
            clearTimeout(this.sidebarTimer);
        },

        cancelPending() {
            clearTimeout(this.debounceTimer);
            clearTimeout(this.loadingTimer);
            this.request?.abort();
            this.request = null;
            this.showLoading = false;
            this.appending = false;
        },

        firstUrl() {
            const { apiUrl, pageSize } = this.$root.dataset;
            return firstPageUrl(apiUrl, { pageSize, search: this.query, ordering: this.ordering, filters: this.filters });
        },

        // Loading states appear only when the wait is longer than the loading delay.
        whenSlow(show) {
            const delay = Number(this.$root.dataset.loadingDelay);
            if (delay > 0) return setTimeout(show, delay);
            show();
            return null;
        },

        async requestPage(url, signal) {
            const data = await loadPage(url, signal);
            if (!Array.isArray(data.results)) throw new Error('Invalid table response');
            return { results: data.results, count: data.count, next: data.next ? new URL(data.next, url).href : null };
        },

        showSuccess() {
            if (!this.successMessage) return;
            clearTimeout(this.toastTimer);
            this.toast = this.successMessage;
            this.successMessage = '';
            this.startToastTimer();
        },

        holdToast() {
            clearTimeout(this.toastTimer);
        },

        startToastTimer() {
            clearTimeout(this.toastTimer);
            this.toastTimer = setTimeout(() => { this.toast = ''; }, 5000);
        },

        refresh(delay = 0) {
            this.cancelPending();
            this.items = [];
            this.nextUrl = null;
            this.count = 0;
            this.error = '';
            this.loading = true;
            this.pendingReload = null;
            this.reloadFailed = false;
            this.activeRowId = null;
            if (this.$refs.scroll) this.$refs.scroll.scrollTop = 0;

            const url = this.firstUrl();
            if (delay) this.debounceTimer = setTimeout(() => this.fetchPage(url), delay);
            else this.fetchPage(url);
        },

        startLoading() {
            const controller = new AbortController();
            this.request = controller;
            this.loading = true;
            this.error = '';
            this.loadingTimer = this.whenSlow(() => { this.showLoading = true; });
            return controller;
        },

        finishLoading() {
            clearTimeout(this.loadingTimer);
            this.request = null;
            this.loading = false;
            this.showLoading = false;
            this.appending = false;
        },

        async fetchPage(url, append = false) {
            this.appending = append;
            const controller = this.startLoading();

            try {
                const page = await this.requestPage(url, controller.signal);
                if (controller.signal.aborted) return;
                this.items = append ? [...this.items, ...page.results] : page.results;
                this.count = page.count ?? this.items.length;
                if (!page.next && document.activeElement === this.$refs.more) this.$refs.scroll.focus();
                this.nextUrl = page.next;
                this.showSuccess();
            } catch {
                if (controller.signal.aborted) return;
                this.error = append ? 'Could not load more rows.' : 'Could not load rows.';
            }
            if (controller.signal.aborted) return;
            this.finishLoading();
            this.$nextTick(() => this.maybeLoadMore());
        },

        // Fetch the rows again after a change, keeping the scroll position and the loaded pages.
        async reload() {
            const target = this.pendingReload;
            if (!target) return;
            this.cancelPending();
            this.reloadFailed = false;
            const controller = this.startLoading();

            try {
                let url = this.firstUrl();
                let rows = [];
                let count;
                // An edited row may have moved down the sort order, and a new one can be anywhere in it.
                let extraPages = { edit: 3, create: 25 }[target.kind] ?? 0;
                const missing = () => target.id != null && extraPages > 0 && !rows.some(row => String(row.id) === target.id);
                let loaded; // The rows that were showing before, in case a new record is filtered out.
                do {
                    const page = await this.requestPage(url, controller.signal);
                    if (controller.signal.aborted) return;
                    if (rows.length >= target.length) extraPages -= 1;
                    rows = [...rows, ...page.results];
                    count = page.count;
                    url = page.next;
                    if (rows.length >= target.length) loaded ??= { rows, url };
                } while (url && (rows.length < target.length || missing()));
                if (target.kind === 'create' && loaded && !rows.some(row => String(row.id) === target.id)) {
                    ({ rows, url } = loaded);
                }
                this.items = rows;
                this.count = count ?? rows.length;
                this.nextUrl = url ? new URL(url, window.location.href).href : null;
            } catch {
                if (controller.signal.aborted) return;
                this.finishLoading();
                this.reloadFailed = true;
                this.error = 'The change was saved, but the rows could not be reloaded.';
                return;
            }
            this.pendingReload = null;
            this.finishLoading();
            await this.$nextTick();
            this.focusRow(target);
            this.showSuccess();
            this.$nextTick(() => this.maybeLoadMore());
        },

        reloadTarget(kind, id) {
            const index = this.items.findIndex(item => String(item.id) === id);
            const nextId = this.items[index + 1]?.id;
            return { kind, id, index: Math.max(index, 0), nextId: String(nextId), length: this.items.length };
        },

        focusRow({ kind, id, index, nextId }) {
            // A new record is marked and shown. The closed dialog gives the focus back to its button.
            if (kind === 'create') {
                const added = [...this.$refs.scroll.querySelectorAll('tbody tr')].find(tr => tr.dataset.rowId === id);
                if (!added) return;
                this.activeRowId = id;
                added.scrollIntoView({ block: 'nearest', inline: 'nearest' });
                return;
            }

            // Leave the focus alone if the user has since moved elsewhere.
            const active = document.activeElement;
            if (active && active !== document.body && !this.$refs.scroll.contains(active)) return;

            const has = key => this.items.some(item => String(item.id) === key);
            const wanted = kind === 'delete' ? nextId : id;
            const nearest = this.items[Math.min(index, this.items.length - 1)];
            const rowId = has(wanted) ? wanted : String(nearest?.id);
            const row = [...this.$refs.scroll.querySelectorAll('tbody tr')].find(tr => tr.dataset.rowId === rowId);
            const link = row?.querySelector('.ws-datatable__menu-button');
            if (!link) {
                this.$refs.scroll.focus();
                return;
            }
            this.activeRowId = rowId;
            link.focus({ preventScroll: true });
            row.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        },

        loadMore() {
            if (this.nextUrl && !this.loading) this.fetchPage(this.nextUrl, true);
        },

        maybeLoadMore() {
            const scroll = this.$refs.scroll;
            if (scroll && this.$root.dataset.infiniteScroll === 'true' && !this.error) {
                if (scroll.scrollTop + scroll.clientHeight >= scroll.scrollHeight - 64) this.loadMore();
            }
        },

        onSearchInput(event) {
            if (event.isComposing) return;
            this.query = event.target.value;
            this.refresh(250);
        },

        clearSearch() {
            this.query = '';
            this.$refs.search.value = '';
            this.refresh();
            this.$refs.search.focus();
        },

        sortBy(key) {
            this.ordering = this.sortDirection(key) === 'ascending' ? `-${key}` : key;
            this.refresh();
        },

        sortDirection(key) {
            const [primary] = this.ordering.split(',');
            if (primary === key) return 'ascending';
            if (primary === `-${key}`) return 'descending';
            return null;
        },

        get filterFields() {
            return [...this.$refs.filters.querySelectorAll('[data-filter-key]')];
        },

        openFilters() {
            for (const field of this.filterFields) {
                const values = this.filters[field.dataset.filterKey] ?? [];
                if (field.multiple) {
                    for (const option of field.options) option.selected = values.includes(option.value);
                } else {
                    field.value = values[0] ?? '';
                }
            }
            this.$refs.filters.show();
        },

        applyFilters() {
            const filters = Object.create(null);
            for (const field of this.filterFields) {
                if (field.disabled) continue;
                if (!field.reportValidity()) return;
                const values = field.multiple ? [...field.selectedOptions].map(option => option.value) : [field.value];
                const selected = values.filter(value => value !== '');
                if (selected.length) filters[field.dataset.filterKey] = selected;
            }
            this.filters = filters;
            this.$refs.filters.close();
            this.refresh();
        },

        clearFilters() {
            this.filters = {};
            this.$refs.filters.close();
            this.refresh();
        },

        // The create form opens in a centred dialog, and the row actions in the sidebar.
        panel(kind) {
            return kind === 'create'
                ? { dialog: this.$refs.createDialog, content: this.$refs.createContent }
                : { dialog: this.$refs.sidebar, content: this.$refs.sidebarContent };
        },

        // The menu floats above the table, so that the scrolling frame cannot clip it.
        placeRowMenu(menu) {
            const button = menu.previousElementSibling.getBoundingClientRect();
            const below = button.bottom + 4;
            const top = below + menu.offsetHeight > window.innerHeight - 8 ? button.top - menu.offsetHeight - 4 : below;
            const left = Math.min(button.left, window.innerWidth - menu.offsetWidth - 8);
            menu.style.top = `${Math.max(8, top)}px`;
            menu.style.left = `${Math.max(8, left)}px`;
        },

        placeRowMenus() {
            this.$refs.scroll?.querySelectorAll('.ws-datatable__menu:popover-open').forEach(menu => this.placeRowMenu(menu));
        },

        // Focus moves to the button first, so a closing dialog has somewhere visible to return it.
        closeRowMenu(link) {
            const menu = link.closest('.ws-datatable__menu');
            menu.hidePopover();
            menu.previousElementSibling.focus({ preventScroll: true });
        },

        openSidebar(event, kind, id) {
            // Leave modified clicks to the browser, so a link can open in a new tab or window.
            if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            const { dialog } = this.panel(kind);
            if (!dialog) return;
            const config = dialog.dataset;
            const template = config[`${kind}Url`];
            if (!template) return;
            event.preventDefault();
            this.resetSidebar();
            this.toast = '';
            this.activeRowId = id == null ? null : String(id);
            this.sidebarKind = kind;
            this.sidebarId = id;
            this.sidebarUrl = id == null ? template : this.actionUrl(template, id);
            this.sidebarTitle = config[`${kind}Title`];
            const page = config[`${kind}Page`];
            this.sidebarPageUrl = page ? (id == null ? page : this.actionUrl(page, id)) : null;
            dialog.showModal();
            this.loadSidebar();
        },

        onSidebarClick(event) {
            // Elements in a fragment can close the sidebar or switch it to another action.
            const control = event.target.closest('[data-sidebar-action]');
            // A table inside this sidebar handles the controls of its own panels.
            if (!control || control.closest('.ws-datatable__sidebar-content') !== event.currentTarget) return;
            const action = control.dataset.sidebarAction;
            if (action === 'close') {
                event.preventDefault();
                this.panel(this.sidebarKind).dialog.close();
            } else {
                this.openSidebar(event, action, this.sidebarId);
            }
        },

        // A table inside the sidebar changed its rows, so the open record's row may be out of date.
        onNestedSave() {
            this.pendingReload = this.reloadTarget('edit', String(this.sidebarId));
            this.reload();
        },

        // The empty space inside a dialog has the dialog as its target too, so only the position
        // tells it apart from the backdrop.
        onBackdrop({ target, currentTarget, clientX, clientY }) {
            if (target !== currentTarget) return false;
            const { left, right, top, bottom } = currentTarget.getBoundingClientRect();
            return clientX < left || clientX > right || clientY < top || clientY > bottom;
        },

        pressBackdrop(event) {
            this.backdropPressed = this.onBackdrop(event);
        },

        // A drag that starts or ends inside, such as selecting text, does not close the dialog.
        clickBackdrop(event) {
            if (this.backdropPressed && this.onBackdrop(event)) event.currentTarget.close();
        },

        // The sidebar is resized by dragging its left edge, or with the arrow keys on that edge.
        startResize(event) {
            if (event.button !== 0) return;
            event.preventDefault();
            event.currentTarget.setPointerCapture(event.pointerId);
        },

        resize(event) {
            if (!event.currentTarget.hasPointerCapture(event.pointerId)) return;
            this.setSidebarWidth(event.currentTarget.parentElement, document.documentElement.clientWidth - event.clientX);
        },

        resizeByKey(event) {
            const dialog = event.currentTarget.parentElement;
            const width = dialog.getBoundingClientRect().width;
            const next = { ArrowLeft: width + 32, ArrowRight: width - 32, Home: 0, End: Infinity }[event.key];
            if (next === undefined) return;
            event.preventDefault();
            this.setSidebarWidth(dialog, next);
        },

        // The width stays on the dialog, so it is kept for the next record until the page is left.
        setSidebarWidth(dialog, width) {
            const clamped = Math.min(Math.max(width, 320), document.documentElement.clientWidth);
            dialog.style.setProperty('--ws-sidebar-width', `${clamped}px`);
        },

        async readFragment(response) {
            const html = await response.text();
            // A whole document (such as a login page after a redirect) is not a fragment.
            if (/^\s*(<!--[\s\S]*?-->\s*)*<(!doctype|html)\b/i.test(html)) throw new Error('Expected an HTML fragment');
            return html;
        },

        showFragment(html) {
            // A template keeps a <form> in the fragment, even when the table is inside another form.
            const template = document.createElement('template');
            template.innerHTML = html;
            this.panel(this.sidebarKind).content.replaceChildren(template.content);
        },

        async loadSidebar() {
            this.sidebarRequest?.abort();
            const controller = new AbortController();
            this.sidebarRequest = controller;
            this.sidebarError = '';
            this.sidebarLoading = true;
            clearTimeout(this.sidebarTimer);
            this.showSidebarLoading = false;
            this.sidebarTimer = this.whenSlow(() => { this.showSidebarLoading = true; });

            try {
                const response = await fetch(this.sidebarUrl, {
                    signal: controller.signal,
                    headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (!response.ok) throw new Error('Could not load the sidebar');
                const html = await this.readFragment(response);
                if (controller.signal.aborted) return;
                this.showFragment(html);
                // The attribute alone does nothing on markup inserted into an open dialog.
                this.panel(this.sidebarKind).content.querySelector('[autofocus]')?.focus();
            } catch {
                if (controller.signal.aborted) return;
                this.sidebarError = 'Could not load this content.';
            }
            clearTimeout(this.sidebarTimer);
            this.showSidebarLoading = false;
            this.sidebarLoading = false;
        },

        async submitSidebar(event) {
            const form = event.target;
            if (form.getAttribute('method')?.toLowerCase() !== 'post') return;
            event.preventDefault();
            event.stopPropagation();
            if (this.sidebarSaving) return;

            const url = new URL(form.getAttribute('action') || this.sidebarUrl, new URL(this.sidebarUrl, window.location.href));
            const body = new FormData(form, event.submitter);
            const version = this.sidebarVersion;
            const kind = ['create', 'delete'].includes(this.sidebarKind) ? this.sidebarKind : 'edit';
            const { dialog, content } = this.panel(this.sidebarKind);
            const id = String(this.sidebarId);
            this.sidebarSaving = true;
            clearTimeout(this.sidebarTimer);
            this.sidebarTimer = this.whenSlow(() => { this.showSaving = true; });
            this.saveError = '';
            if (event.submitter) event.submitter.disabled = true;

            try {
                // The request is not aborted on close, because the server may already be saving.
                const response = await fetch(url, {
                    method: 'POST',
                    body,
                    headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (response.status === 204) {
                    if (version === this.sidebarVersion) dialog.close();
                    // The server names a new record in this header, so that its row can be shown.
                    this.pendingReload = this.reloadTarget(kind, kind === 'create' ? response.headers.get('X-Record-Id') : id);
                    const { savedMessage, deletedMessage, createdMessage } = this.$root.dataset;
                    this.successMessage = { create: createdMessage, delete: deletedMessage }[kind] ?? savedMessage;
                    this.reload();
                    // Lets a table that holds this one in its sidebar refresh its own rows.
                    this.$root.dispatchEvent(new CustomEvent('ws-datatable:saved', { bubbles: true }));
                    return;
                }
                if (!response.ok && response.status !== 422) throw new Error('Could not save');
                const html = await this.readFragment(response);
                if (version !== this.sidebarVersion) return;
                this.showFragment(html);
                content.querySelector('[aria-invalid="true"]')?.focus();
            } catch {
                if (version !== this.sidebarVersion) return;
                this.saveError = 'Could not save. Try again.';
            }
            if (version !== this.sidebarVersion) return;
            clearTimeout(this.sidebarTimer);
            this.showSaving = false;
            this.sidebarSaving = false;
            if (event.submitter) event.submitter.disabled = false;
        },

        resetSidebar() {
            this.sidebarRequest?.abort();
            this.sidebarRequest = null;
            this.sidebarVersion += 1;
            this.$refs.sidebarContent?.replaceChildren();
            this.$refs.createContent?.replaceChildren();
            this.sidebarError = '';
            this.saveError = '';
            this.sidebarLoading = false;
            this.sidebarSaving = false;
            clearTimeout(this.sidebarTimer);
            this.showSidebarLoading = false;
            this.showSaving = false;
        },

        actionUrl(template, id) {
            if (id == null) return null;
            return template.replaceAll('{id}', encodeURIComponent(String(id)));
        },
    }));
});
