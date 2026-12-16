//
//  ApplicationSubmitSuccess.ts
//  CompactConnect
//
//  Created by InspiringApps on 12/10/2026.
//

import { Component, Vue, toNative } from 'vue-facing-decorator';
import InputButton from '@components/Forms/InputButton/InputButton.vue';
import CheckCircleIcon from '@components/Icons/CheckCircle/CheckCircle.vue';
import ClipboardCheckIcon from '@components/Icons/ClipboardCheckIcon/ClipboardCheckIcon.vue';
import ClockIcon from '@components/Icons/ClockIcon/ClockIcon.vue';
import EnvelopeIcon from '@components/Icons/EnvelopeIcon/EnvelopeIcon.vue';

@Component({
    name: 'ApplicationSubmitSuccess',
    components: {
        InputButton,
        CheckCircleIcon,
        ClipboardCheckIcon,
        ClockIcon,
        EnvelopeIcon,
    }
})
class ApplicationSubmitSuccess extends Vue {
    //
    // Computed
    //
    get compactType(): string {
        return this.$store.state.user.currentCompact?.type || String(this.$route.params.compact || '');
    }

    get isUpdated(): boolean {
        return this.$route.query.updated === 'true';
    }

    get successTitle(): string {
        return (this.isUpdated)
            ? this.$t('application.submitUpdateSuccessTitle')
            : this.$t('application.submitSuccessTitle');
    }

    //
    // Methods
    //
    goToDashboard(): void {
        this.$store.dispatch('user/getApplicationsRequestLicensee');
        this.$router.push({
            name: 'LicenseeDashboard',
            params: { compact: this.compactType },
        });
    }
}

export default toNative(ApplicationSubmitSuccess);

// export default ApplicationSubmitSuccess;
