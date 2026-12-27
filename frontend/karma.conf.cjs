const path = require('path');

module.exports = function (config) {
  config.set({
    basePath: '',
    frameworks: ['jasmine', '@angular-devkit/build-angular'],
    plugins: [
      require('karma-jasmine'),
      require('karma-chrome-launcher'),
      require('karma-coverage'),
      require('@angular-devkit/build-angular/plugins/karma'),
    ],
    reporters: ['progress'],
    browsers: ['ChromeHeadless'],
    singleRun: true,
    restartOnFileChange: false,
    coverageReporter: {
      dir: path.join(__dirname, '../.aidlc/work/reports/frontend'),
      subdir: '.',
      reporters: [{ type: 'lcovonly', file: 'lcov.info' }, { type: 'text-summary' }],
    },
  });
};
