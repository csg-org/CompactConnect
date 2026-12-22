//
//  InputFile.spec.ts
//  InspiringApps modules
//
//  Created by InspiringApps on 7/8/2020.
//

import { nextTick } from 'vue';
import { expect } from 'chai';
import { mountShallow } from '@tests/helpers/setup';
import InputFile from '@components/Forms/InputFile/InputFile.vue';
import { FormInput } from '@models/FormInput/FormInput.model';
import Joi from 'joi';

describe('InputFile component', async () => {
    it('should mount the component', async () => {
        const wrapper = await mountShallow(InputFile, {
            props: {
                formInput: new FormInput(),
            },
        });

        expect(wrapper.exists()).to.equal(true);
        expect(wrapper.findComponent(InputFile).exists()).to.equal(true);
    });
    it('should successfully not trigger validation error when select is clicked', async () => {
        const wrapper = await mountShallow(InputFile, {
            props: {
                formInput: new FormInput({
                    validation: Joi.array().min(1),
                }),
            },
        });
        const component = wrapper.vm;
        const addFiles = wrapper.find('.add-files');

        await addFiles.trigger('click');

        expect(component.formInput.errorMessage).to.equal('');
        expect(wrapper.find('.form-field-error').exists()).to.equal(false);
    });
    it('should successfully trigger validation error if file selection cancelled', async () => {
        const wrapper = await mountShallow(InputFile, {
            props: {
                formInput: new FormInput({
                    validation: Joi.array().min(1),
                }),
            },
        });
        const component = wrapper.vm;

        await component.cancel(component.formInput);
        await nextTick();

        expect(component.formInput.errorMessage).to.equal('Required field');
        expect(wrapper.find('.form-field-error').exists()).to.equal(true);
    });
    it('should keep a rejected selection invalid when validateAll re-runs validate', async () => {
        const formInput = new FormInput({
            fileConfig: {
                accepts: ['application/pdf'],
                allowMultiple: false,
                maxSizeMbPer: 1,
                maxSizeMbAll: 1,
            },
        });
        const wrapper = await mountShallow(InputFile, { props: { formInput }});
        const component = wrapper.vm;
        const rejectedFile = new File(['x'], 'bad.txt', { type: 'text/plain' });

        component.selectedFiles = [rejectedFile];
        component.validateSelectedFiles(formInput);

        expect(formInput.isValid).to.equal(false);
        expect(formInput.value).to.equal(component.selectedFiles);

        formInput.validate();

        expect(formInput.isValid).to.equal(false);
        expect(formInput.errorMessage).to.equal('Wrong file type');
    });
    it('should ignore drops while the section fieldset is disabled', async () => {
        const formInput = new FormInput({
            fileConfig: {
                accepts: ['application/pdf'],
                allowMultiple: false,
                maxSizeMbPer: 1,
                maxSizeMbAll: 1,
            },
        });
        const wrapper = await mountShallow(InputFile, { props: { formInput }});
        const component = wrapper.vm;
        const fieldset = document.createElement('fieldset');
        const dropFile = new File(['x'], 'doc.pdf', { type: 'application/pdf' });

        fieldset.disabled = true;
        fieldset.appendChild(wrapper.element);
        document.body.appendChild(fieldset);
        component.drop({
            dataTransfer: { files: [dropFile] },
            stopPropagation: () => undefined,
            preventDefault: () => undefined,
        } as any);
        await nextTick();
        fieldset.remove();

        expect(component.selectedFiles.length).to.equal(0);
        expect(formInput.isValid).to.equal(false);
    });
    it('should reject empty files and validate extensions when configured', async () => {
        const formInput = new FormInput({
            fileConfig: {
                accepts: [
                    'application/pdf',
                    'image/png',
                    'image/jpeg',
                    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                ],
                acceptExtensions: ['pdf', 'jpg', 'jpeg', 'png', 'docx'],
                allowMultiple: true,
                minSizeBytes: 1,
                maxSizeMbPer: 10,
                maxSizeMbAll: 50,
            },
        });
        const wrapper = await mountShallow(InputFile, { props: { formInput }});
        const component = wrapper.vm;

        component.selectedFiles = [new File([''], 'empty.pdf', { type: 'application/pdf' })];
        component.validateSelectedFiles(formInput);
        expect(formInput.isValid).to.equal(false);
        expect(formInput.errorMessage).to.equal('File cannot be empty');

        component.selectedFiles = [new File(['x'], 'bad.jfif', { type: 'image/jpeg' })];
        component.validateSelectedFiles(formInput);
        expect(formInput.isValid).to.equal(false);
        expect(formInput.errorMessage).to.equal('Wrong file type');

        component.selectedFiles = [new File(['x'], 'noextension', { type: 'application/pdf' })];
        component.validateSelectedFiles(formInput);
        expect(formInput.isValid).to.equal(false);
        expect(formInput.errorMessage).to.equal('Wrong file type');

        component.selectedFiles = [new File(['x'], 'notes.docx', { type: '' })];
        component.validateSelectedFiles(formInput);
        expect(formInput.isValid).to.equal(true);
        expect(formInput.errorMessage).to.equal('');
    });
});
