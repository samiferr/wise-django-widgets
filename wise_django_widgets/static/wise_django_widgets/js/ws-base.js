(() => {
    async function requestSuggestions(url, signal) {
        const response = await fetch(url, { headers: { Accept: 'application/json' }, signal });
        if (!response.ok) throw new Error('Suggestion request failed');
        return response.json();
    }

    function firstPageUrl(apiUrl, { pageSize, search, ordering, filters = {} }) {
        const url = new URL(apiUrl, document.baseURI);
        for (const [key, values] of Object.entries(filters)) {
            url.searchParams.delete(key);
            for (const value of values) url.searchParams.append(key, value);
        }
        url.searchParams.set('page', '1');
        url.searchParams.set('page_size', pageSize);
        if (search) url.searchParams.set('search', search);
        else url.searchParams.delete('search');
        if (ordering) url.searchParams.set('ordering', ordering);
        return url;
    }

    function cellValue(item, key, format) {
        const value = Object.hasOwn(item, key) ? item[key] : key.split(/\.|__/).reduce(
            (object, part) => object != null && Object.hasOwn(object, part) ? object[part] : undefined,
            item,
        );
        const text = value == null ? '' : String(value);
        if (format === 'uppercase') return text.toUpperCase();
        if (format === 'lowercase') return text.toLowerCase();
        return text;
    }

    function wsAutocompleteBase(loadSuggestions = requestSuggestions, overrides = {}) {
        const component = {
            query: '',
            selected: null,
            items: [],
            activeIndex: -1,
            isOpen: false,
            loading: false,
            nextUrl: null,
            error: '',
            debounceTimer: null,
            abortController: null,
            cellValue,

            init() {
                this.query = this.$el.querySelector('[x-ref="input"]').value;
            },

            destroy() {
                this.cancelPending();
            },

            get emptyMessage() {
                return 'No matches found.';
            },

            get activeOptionId() {
                return this.isOpen && this.items[this.activeIndex] ? this.optionId(this.activeIndex) : null;
            },

            optionId(index) {
                return this.$id('ws-autocomplete-option', index);
            },

            isSelected(item) {
                return this.selected !== null && String(this.selected.id) === String(item.id);
            },

            canSuggest() {
                const input = this.$refs.input;
                return !input.matches(':disabled') && !input.readOnly;
            },

            cancelPending() {
                clearTimeout(this.debounceTimer);
                this.debounceTimer = null;
                this.abortController?.abort();
                this.abortController = null;
                this.loading = false;
            },

            resetResults() {
                this.cancelPending();
                this.items = [];
                this.nextUrl = null;
                this.error = '';
                this.activeIndex = -1;
                this.$refs.panel.scrollTop = 0;
            },

            openDropdown() {
                if (this.isOpen || !this.canSuggest()) return;
                this.isOpen = true;
                this.search();
            },

            closeDropdown() {
                if (!this.isOpen) return;
                this.isOpen = false;
                this.resetResults();
                this.onClose?.();
            },

            onQueryInput(event) {
                this.query = event.target.value;
                this.onSearchEdit?.();
                this.resetResults();
                if (!this.canSuggest()) return;
                this.isOpen = true;
                this.loading = true;
                if (event.isComposing) return;

                this.debounceTimer = setTimeout(() => {
                    this.debounceTimer = null;
                    this.search();
                }, 250);
            },

            search() {
                const { apiUrl, pageSize } = this.$root.dataset;
                const search = this.query === this.selected?.label ? '' : this.query;
                this.fetchPage(firstPageUrl(apiUrl, { pageSize, search }));
            },

            async fetchPage(url, append = false) {
                const controller = new AbortController();
                this.abortController = controller;
                this.loading = true;
                this.error = '';

                try {
                    const data = await loadSuggestions(url, controller.signal);
                    if (controller.signal.aborted) return;
                    if (!Array.isArray(data.results)) throw new Error('Invalid suggestion response');

                    const nextUrl = data.next ? new URL(data.next, url).href : null;
                    this.items = append ? this.items.concat(data.results) : data.results;
                    this.nextUrl = nextUrl;
                    if (append && !nextUrl && document.activeElement === this.$refs.more) {
                        this.$refs.input.focus();
                    }
                } catch {
                    if (controller.signal.aborted) return;
                    this.error = append ? 'Could not load more suggestions.' : 'Could not load suggestions.';
                } finally {
                    if (!controller.signal.aborted) {
                        this.loading = false;
                        this.abortController = null;
                    }
                }
            },

            loadMore() {
                if (this.isOpen && this.nextUrl && !this.loading) {
                    this.fetchPage(this.nextUrl, true);
                }
            },

            onScroll(event) {
                const panel = event.target;
                if (panel.scrollTop + panel.clientHeight >= panel.scrollHeight - 48) {
                    this.loadMore();
                }
            },

            onArrow(event, direction) {
                if (event.isComposing || !this.canSuggest()) return;
                event.preventDefault();
                if (!this.isOpen) {
                    this.openDropdown();
                    return;
                }
                if (!this.items.length) return;

                this.activeIndex = Math.max(0, Math.min(this.activeIndex + direction, this.items.length - 1));
                this.$nextTick(() => {
                    document.getElementById(this.activeOptionId)?.scrollIntoView({ block: 'nearest' });
                });
                if (direction === 1 && this.activeIndex >= this.items.length - 3) this.loadMore();
            },

            onEnter(event) {
                if (event.isComposing || !this.isOpen) return;
                event.preventDefault();
                const activeItem = this.items[this.activeIndex];
                if (activeItem) this.selectOption(activeItem);
                else this.closeDropdown();
            },

            onEscape(event) {
                if (event.isComposing || !this.isOpen) return;
                event.preventDefault();
                this.$refs.input.focus();
                this.closeDropdown();
            },

            selectOption(item) {
                this.selected = item;
                this.commitValue(item);
                this.$refs.input.focus();
                this.closeDropdown();
            },

            clearSelection() {
                this.selected = null;
                this.commitValue(null);
                this.$refs.input.focus();
                this.closeDropdown();
            },

            setDisplayValue(value) {
                this.query = value;
                this.$refs.input.value = value;
            },

            restoreValue() {
                this.query = this.$refs.input.value;
                this.selected = null;
                this.closeDropdown();
            },
        };

        return Object.defineProperties(component, Object.getOwnPropertyDescriptors(overrides));
    }

    window.wsAutocompleteBase = wsAutocompleteBase;
    window.wsTableData = { requestSuggestions, firstPageUrl, cellValue };
})();
