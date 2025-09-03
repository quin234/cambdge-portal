# Registered Units Feature

## Overview
This feature allows students to view and print their registered units for any semester. It's similar to the existing results printing feature but focuses on unit registration status rather than academic performance.

## Features

### 1. View Registered Units
- Students can view all units they have registered for in a specific semester
- Shows unit code, unit name, unit type (Core/Elective), and registration status
- Displays summary statistics (total units, core units, elective units)

### 2. Print Functionality
- Direct printing with optimized print styles
- Professional letterhead and footer (same as results)
- Print-friendly layout that hides navigation elements

### 3. PDF Download
- Download as PDF functionality (currently triggers print dialog for PDF saving)
- Can be enhanced with proper PDF generation libraries

### 4. Semester Filtering
- Filter units by semester
- Automatically shows current semester by default
- Easy switching between different semesters

## Implementation Details

### Files Created/Modified

#### 1. View Function (`cambridge/views.py`)
- `student_registered_units_print()` - Main view function
- Handles semester filtering and data preparation
- Provides context for template rendering

#### 2. URL Configuration (`cambridge/urls.py`)
- Added route: `student-registered-units-print/`
- Maps to the new view function

#### 3. Template (`cambridge/templates/cambridge/student_registered_units_print.html`)
- Professional print layout with letterhead
- Responsive design for both screen and print
- Semester filtering interface
- Print and download buttons

#### 4. Dashboard Integration (`cambridge/templates/cambridge/dashboard.html`)
- Added "View & Print Registered Units" button in My Units section
- Added "View Registered Units" button in Results section
- Consistent with existing UI patterns

### Data Source
The feature uses the existing `Result` model to determine registered units:
- Units with `total_marks > 0` are considered "Registered"
- Units with `total_marks = 0` are considered "Pending"
- Unit types (Core/Elective) are determined from `CourseUnit` model

### Styling
- Uses existing Bootstrap classes for consistency
- Custom CSS for print optimization
- Responsive design for different screen sizes
- Professional color scheme matching the institution's branding

## Usage

### For Students
1. Navigate to the Dashboard
2. Go to "My Units" section
3. Click "View & Print Registered Units" button
4. Select desired semester (if multiple available)
5. Print or download the report

### For Administrators
- No additional configuration required
- Uses existing data models and relationships
- Integrates seamlessly with current system

## Technical Features

### Print Optimization
- CSS media queries for print styles
- Hidden navigation elements during printing
- Optimized font sizes and spacing for paper output
- Page break controls

### Responsive Design
- Grid-based layout that adapts to screen size
- Mobile-friendly interface
- Consistent with existing dashboard design

### Security
- Student authentication required
- Students can only view their own units
- Session-based access control

## Future Enhancements

### 1. PDF Generation
- Integrate with libraries like `reportlab` or `weasyprint`
- Generate actual PDF files instead of print-to-PDF
- Add watermarking and digital signatures

### 2. Email Functionality
- Send registered units report via email
- Scheduled reports for academic advisors
- Bulk email for course coordinators

### 3. Advanced Filtering
- Filter by unit type (Core/Elective)
- Filter by academic year
- Search functionality for unit names

### 4. Export Options
- Excel export
- CSV export
- JSON API endpoint

## Dependencies
- Django framework
- Existing models: Student, Unit, Result, CourseUnit
- Bootstrap CSS framework
- Font Awesome icons

## Browser Compatibility
- Modern browsers (Chrome, Firefox, Safari, Edge)
- Print functionality works across all browsers
- Responsive design for mobile devices

## Testing
- Tested with Django check command
- No syntax errors or import issues
- Compatible with existing codebase structure
