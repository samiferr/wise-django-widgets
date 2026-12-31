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
        sidebarRequest: null,
        sidebarVersion: 0,

        init() {
            this.ordering = this.$el.dataset.ordering;
            this.refresh();
        },

        destroy() {
            this.cancelPending();
            this.sidebarRequest?.abort();
        },

        cancelPending() {
            clearTimeout(this.debounceTimer);
            clearTimeout(this.loadingTimer);
            this.request?.abort();
            this.request = null;
            this.showLoading = false;
        },

        refresh(delay = 0) {
            this.cancelPending();
            this.items = [];
            this.nextUrl = null;
            this.count = 0;
            this.error = '';
            this.loading = true;
            if (this.$refs.scroll) this.$refs.scroll.scrollTop = 0;

            const { apiUrl, pageSize } = this.$root.dataset;
            const url = firstPageUrl(apiUrl, { pageSize, search: this.query, ordering: this.ordering, filters: this.filters });
            if (delay) this.debounceTimer = setTimeout(() => this.fetchPage(url), delay);
            else this.fetchPage(url);
        },

        async fetchPage(url, append = false) {
            const controller = new AbortController();
            const delay = Number(this.$root.dataset.loadingDelay);
            this.request = controller;
            this.loading = true;
            this.error = '';
            if (delay > 0) this.loadingTimer = setTimeout(() => { this.showLoading = true; }, delay);
            else this.showLoading = true;

            try {
                const data = await loadPage(url, controller.signal);
                if (controller.signal.aborted) return;
                if (!Array.isArray(data.results)) throw new Error('Invalid table response');
                const next = data.next ? new URL(data.next, url).href : null;
                this.items = append ? [...this.items, ...data.results] : data.results;
                this.count = data.count ?? this.items.length;
                if (!next && document.activeElement === this.$refs.more) this.$refs.scroll.focus();
                this.nextUrl = next;
            } catch {
                if (controller.signal.aborted) return;
                this.error = append ? 'Could not load more rows.' : 'Could not load rows.';
            } finally {
                if (!controller.signal.aborted) {
                    clearTimeout(this.loadingTimer);
                    this.request = null;
                    this.loading = false;
                    this.showLoading = false;
                    this.$nextTick(() => this.maybeLoadMore());
                }
            }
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

        sortIndicator(key) {
            const direction = this.sortDirection(key);
            if (direction === 'ascending') return '▲';
            if (direction === 'descending') return '▼';
            return '↕';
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
            this.$refs.filters.showModal();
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

        openSidebar(event, kind, id) {
            // Leave modified clicks to the browser, so a link can open in a new tab or window.
            if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            const config = this.$refs.sidebar.dataset;
            const template = config[`${kind}Url`];
            if (!template) return;
            event.preventDefault();
            this.resetSidebar();
            this.sidebarId = id;
            this.sidebarUrl = this.actionUrl(template, id);
            this.sidebarTitle = config[`${kind}Title`];
            this.sidebarPageUrl = config[`${kind}Page`] ? this.actionUrl(config[`${kind}Page`], id) : null;
            this.$refs.sidebar.showModal();
            this.loadSidebar();
        },

        onSidebarClick(event) {
            // Elements in a fragment can close the sidebar or switch it to another action.
            const control = event.target.closest('[data-sidebar-action]');
            if (!control) return;
            const action = control.dataset.sidebarAction;
            if (action === 'close') {
                event.preventDefault();
                this.$refs.sidebar.close();
            } else {
                this.openSidebar(event, action, this.sidebarId);
            }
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
            this.$refs.sidebarContent.replaceChildren(template.content);
        },

        async loadSidebar() {
            this.sidebarRequest?.abort();
            const controller = new AbortController();
            this.sidebarRequest = controller;
            this.sidebarError = '';
            this.sidebarLoading = true;

            try {
                const response = await fetch(this.sidebarUrl, {
                    signal: controller.signal,
                    headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (!response.ok) throw new Error('Could not load the sidebar');
                const html = await this.readFragment(response);
                if (controller.signal.aborted) return;
                this.showFragment(html);
            } catch {
                if (controller.signal.aborted) return;
                this.sidebarError = 'Could not load this content.';
            }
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
            this.sidebarSaving = true;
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
                    if (version === this.sidebarVersion) this.$refs.sidebar.close();
                    this.refresh();
                    this.$refs.scroll.focus();
                    return;
                }
                if (!response.ok && response.status !== 422) throw new Error('Could not save');
                const html = await this.readFragment(response);
                if (version !== this.sidebarVersion) return;
                this.showFragment(html);
                this.$refs.sidebarContent.querySelector('[aria-invalid="true"]')?.focus();
            } catch {
                if (version !== this.sidebarVersion) return;
                this.saveError = 'Could not save. Try again.';
            }
            if (version !== this.sidebarVersion) return;
            this.sidebarSaving = false;
            if (event.submitter) event.submitter.disabled = false;
        },

        resetSidebar() {
            this.sidebarRequest?.abort();
            this.sidebarRequest = null;
            this.sidebarVersion += 1;
            this.$refs.sidebarContent.replaceChildren();
            this.sidebarError = '';
            this.saveError = '';
            this.sidebarLoading = false;
            this.sidebarSaving = false;
        },

        actionUrl(template, id) {
            if (id == null) return null;
            return template.replaceAll('{id}', encodeURIComponent(String(id)));
        },
    }));
});
