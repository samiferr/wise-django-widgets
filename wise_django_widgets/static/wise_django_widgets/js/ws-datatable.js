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
        detailHtml: '',
        detailPageUrl: null,
        detailError: '',
        detailLoading: false,
        detailUrl: '',
        detailRequest: null,

        init() {
            this.ordering = this.$el.dataset.ordering;
            this.refresh();
        },

        destroy() {
            this.cancelPending();
            this.detailRequest?.abort();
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

        openDetails(event, id) {
            // Leave modified clicks to the browser, so the link can open in a new tab or window.
            if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
            event.preventDefault();
            const link = event.currentTarget;
            this.resetDetails();
            this.detailUrl = this.actionUrl(link.dataset.sidebarUrl, id);
            this.detailPageUrl = link.href;
            this.$refs.details.showModal();
            this.loadDetails();
        },

        async loadDetails() {
            this.detailRequest?.abort();
            const controller = new AbortController();
            this.detailRequest = controller;
            this.detailError = '';
            this.detailLoading = true;

            try {
                const response = await fetch(this.detailUrl, {
                    signal: controller.signal,
                    headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
                });
                if (!response.ok) throw new Error('Could not load details');
                const html = await response.text();
                // A whole document (such as a login page after a redirect) is not a detail fragment.
                if (/^\s*(<!--[\s\S]*?-->\s*)*<(!doctype|html)\b/i.test(html)) throw new Error('Expected an HTML fragment');
                if (controller.signal.aborted) return;
                this.detailHtml = html;
            } catch {
                if (controller.signal.aborted) return;
                this.detailError = 'Could not load details.';
            }
            this.detailLoading = false;
        },

        resetDetails() {
            this.detailRequest?.abort();
            this.detailRequest = null;
            this.detailHtml = '';
            this.detailError = '';
            this.detailLoading = false;
        },

        actionUrl(template, id) {
            if (id == null) return null;
            return template.replaceAll('{id}', encodeURIComponent(String(id)));
        },
    }));
});
